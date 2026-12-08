"""Polite HTTP client used by every connector and by contact extraction.

* respects robots.txt (RFC 9309 semantics, cached per host)
* per-host rate limiting shared across worker processes through Redis
* timeouts, retries with exponential backoff, Retry-After for 429/503
* bounded response size and robust Japanese charset decoding (Shift_JIS / EUC-JP / UTF-8)
* never sends cookies or credentials to crawled sites and never attempts to pass CAPTCHAs / logins
"""

from __future__ import annotations

import ipaddress
import logging
import socket
import sys
import threading
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import requests
from bs4.dammit import UnicodeDammit

from app.config import Settings, get_settings
from app.http.robots import RobotsTxt

log = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}
REDIRECT_STATUSES = {301, 302, 303, 307, 308}
MAX_REDIRECTS = 8

_dns_cache: dict[str, bool] = {}
_dns_lock = threading.Lock()


def host_resolves_public(host: str) -> bool:
    """SSRF guard: every address the host resolves to must be a global (public) IP."""
    host = host.split(":")[0].strip("[]").lower()
    with _dns_lock:
        if host in _dns_cache:
            return _dns_cache[host]
    try:
        infos = socket.getaddrinfo(host, None)
        ok = bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)
    except (socket.gaierror, UnicodeError, ValueError):
        ok = False
    with _dns_lock:
        if len(_dns_cache) > 50_000:
            _dns_cache.clear()
        _dns_cache[host] = ok
    return ok


@dataclass
class FetchResult:
    url: str
    final_url: str | None = None
    status_code: int | None = None
    text: str = ""
    content_type: str = ""
    headers: dict = field(default_factory=dict)
    cookies: list[str] = field(default_factory=list)
    error: str | None = None
    blocked_by_robots: bool = False

    @property
    def ok(self) -> bool:
        return self.error is None and self.status_code is not None and 200 <= self.status_code < 400

    @property
    def is_html(self) -> bool:
        return "html" in self.content_type or (not self.content_type and "<html" in self.text[:2000].lower())


class _HostThrottle:
    """Cross-process per-host throttle (Redis SET NX PX), with an in-process fallback."""

    def __init__(self, redis_url: str | None):
        self._local: dict[str, float] = {}
        self._lock = threading.Lock()
        self._redis = None
        if redis_url:
            try:
                import redis

                client = redis.Redis.from_url(redis_url, socket_timeout=2)
                client.ping()
                self._redis = client
            except Exception as exc:  # pragma: no cover - redis optional
                log.warning("Redis unavailable for throttling, using local throttle: %s", exc)

    def wait(self, host: str, delay: float) -> None:
        if delay <= 0:
            return
        if self._redis is not None:
            key = f"throttle:{host}"
            ms = int(delay * 1000)
            for _ in range(600):
                try:
                    if self._redis.set(key, "1", nx=True, px=ms):
                        return
                    ttl = self._redis.pttl(key)
                except Exception:
                    break
                time.sleep(max(ttl, 50) / 1000 if ttl and ttl > 0 else 0.05)
        while True:
            with self._lock:
                now = time.monotonic()
                next_ok = self._local.get(host, 0)
                if now >= next_ok:
                    self._local[host] = now + delay
                    return
                sleep_for = next_ok - now
            time.sleep(sleep_for)


class PoliteFetcher:
    def __init__(self, settings: Settings | None = None, use_redis: bool = True):
        self.settings = settings or get_settings()
        self.user_agent = self.settings.crawler_user_agent
        self._throttle = _HostThrottle(self.settings.redis_url if use_redis else None)
        self._robots: dict[str, tuple[float, RobotsTxt | None, bool]] = {}
        self._robots_lock = threading.Lock()
        self._local = threading.local()

    # ------------------------------------------------------------------ session
    def _session(self) -> requests.Session:
        s = getattr(self._local, "session", None)
        if s is None:
            s = requests.Session()
            s.headers.update(
                {
                    "User-Agent": self.user_agent,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "ja,en;q=0.5",
                }
            )
            self._local.session = s
        return s

    # ------------------------------------------------------------------ robots
    def _robots_for(self, scheme: str, netloc: str) -> tuple[RobotsTxt | None, bool]:
        """Returns (parser, disallow_all). parser None + disallow_all False => allow all."""
        key = f"{scheme}://{netloc}"
        now = time.time()
        with self._robots_lock:
            cached = self._robots.get(key)
            if cached and now - cached[0] < self.settings.robots_cache_ttl:
                return cached[1], cached[2]
        parser: RobotsTxt | None = None
        disallow_all = False
        try:
            if not host_resolves_public(netloc):
                raise requests.ConnectionError("non-public or unresolvable host")
            self._throttle.wait(netloc, self.settings.per_host_delay)
            resp = self._session().get(f"{key}/robots.txt", timeout=self.settings.request_timeout, allow_redirects=False)
            if resp.status_code in REDIRECT_STATUSES and resp.headers.get("Location"):
                target = urljoin(resp.url, resp.headers["Location"])
                if not host_resolves_public(urlsplit(target).hostname or ""):
                    raise requests.ConnectionError("robots redirect to non-public host")
                resp = self._session().get(target, timeout=self.settings.request_timeout)
            if resp.status_code in (401, 403):
                disallow_all = True  # conservative: access to robots.txt is restricted
            elif 400 <= resp.status_code < 500:
                parser = None  # no robots.txt => everything allowed
            elif resp.status_code >= 500:
                disallow_all = True  # RFC 9309: server error => assume complete disallow
            else:
                raw = resp.content[:500_000]
                text = UnicodeDammit(raw).unicode_markup or ""
                parser = RobotsTxt.parse(text)
        except requests.RequestException:
            disallow_all = True  # unreachable: do not crawl
        with self._robots_lock:
            self._robots[key] = (now, parser, disallow_all)
        return parser, disallow_all

    def allowed(self, url: str) -> bool:
        p = urlsplit(url)
        parser, disallow_all = self._robots_for(p.scheme, p.netloc)
        if disallow_all:
            return False
        if parser is None:
            return True
        return parser.can_fetch(self.user_agent, url)

    def crawl_delay(self, url: str) -> float:
        p = urlsplit(url)
        parser, _ = self._robots_for(p.scheme, p.netloc)
        delay = self.settings.per_host_delay
        if parser is not None:
            try:
                cd = parser.crawl_delay(self.user_agent)
                if cd:
                    delay = max(delay, min(float(cd), 30.0))
            except Exception:
                pass
        return delay

    # ------------------------------------------------------------------ fetch
    def get(
        self,
        url: str,
        *,
        check_robots: bool = True,
        params: dict | None = None,
        headers: dict | None = None,
        min_delay: float | None = None,
        timeout: float | None = None,
    ) -> FetchResult:
        result = FetchResult(url=url)
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or not p.netloc:
            result.error = "invalid_url"
            return result
        if check_robots and not self.allowed(url):
            result.blocked_by_robots = True
            result.error = "robots_disallowed"
            return result
        delay = self.crawl_delay(url) if check_robots else self.settings.per_host_delay
        if min_delay is not None:
            delay = max(delay, min_delay)

        attempts = max(1, self.settings.max_retries)
        backoff = 1.5
        current = url
        hops = 0
        attempt = 0
        while True:
            attempt += 1
            cp = urlsplit(current)
            if not host_resolves_public(cp.hostname or ""):
                result.error = "dns_error_or_private_address"
                return result
            self._throttle.wait(cp.netloc, delay)
            try:
                resp = self._session().get(
                    current,
                    params=params if hops == 0 else None,
                    headers=headers,
                    timeout=timeout or self.settings.request_timeout,
                    stream=True,
                    allow_redirects=False,
                )
            except requests.Timeout:
                result.error = "timeout"
            except requests.exceptions.SSLError:
                result.error = "ssl_error"
                return result
            except requests.ConnectionError:
                result.error = "connection_error"
            except requests.RequestException as exc:
                result.error = f"request_error: {exc.__class__.__name__}"
            else:
                if resp.status_code in REDIRECT_STATUSES and resp.headers.get("Location"):
                    resp.close()
                    hops += 1
                    if hops > MAX_REDIRECTS:
                        result.error = "too_many_redirects"
                        return result
                    nxt = urljoin(resp.url, resp.headers["Location"])
                    np_ = urlsplit(nxt)
                    if np_.scheme not in ("http", "https"):
                        result.error = "invalid_redirect"
                        return result
                    if check_robots and np_.netloc != cp.netloc and not self.allowed(nxt):
                        result.final_url = nxt
                        result.blocked_by_robots = True
                        result.error = "robots_disallowed"
                        return result
                    current = nxt
                    attempt = 0
                    continue
                result.status_code = resp.status_code
                result.final_url = resp.url
                result.content_type = resp.headers.get("Content-Type", "").lower()
                result.headers = {k.lower(): v for k, v in resp.headers.items()}
                result.cookies = list(resp.cookies.keys())
                if resp.status_code in RETRY_STATUSES and attempt < attempts:
                    retry_after = resp.headers.get("Retry-After", "")
                    wait = float(retry_after) if retry_after.isdigit() else backoff ** attempt
                    resp.close()
                    time.sleep(min(wait, 60))
                    continue
                body = self._read_limited(resp)
                result.text = self._decode(body, resp)
                result.error = None if resp.status_code < 400 else f"http_{resp.status_code}"
                return result
            if attempt >= attempts:
                return result
            time.sleep(backoff ** attempt)

    def get_json(self, url: str, *, params: dict | None = None, headers: dict | None = None, min_delay: float = 1.0) -> tuple[FetchResult, dict | list | None]:
        """For official APIs: no robots.txt check (API terms govern access), still throttled."""
        res = self.get(url, check_robots=False, params=params, headers={"Accept": "application/json", **(headers or {})}, min_delay=min_delay)
        data = None
        if res.text:
            try:
                import json

                data = json.loads(res.text)
            except ValueError:
                data = None
        return res, data

    def _read_limited(self, resp: requests.Response) -> bytes:
        chunks, size = [], 0
        try:
            for chunk in resp.iter_content(65536):
                chunks.append(chunk)
                size += len(chunk)
                if size >= self.settings.max_response_bytes:
                    break
        finally:
            resp.close()
        return b"".join(chunks)

    @staticmethod
    def _decode(body: bytes, resp: requests.Response) -> str:
        if not body:
            return ""
        declared = None
        ctype = resp.headers.get("Content-Type", "")
        if "charset=" in ctype.lower():
            declared = ctype.lower().split("charset=")[-1].split(";")[0].strip().strip("\"'")
        candidates = [declared] if declared else []
        dammit = UnicodeDammit(body, candidates, is_html=True, smart_quotes_to=None)
        if dammit.unicode_markup:
            return dammit.unicode_markup
        return body.decode("utf-8", errors="replace")

    # ------------------------------------------------------------------ JS rendering
    def _launch_browser(self, pw):
        """Server (Docker): Playwright's own Chromium from the image.
        Desktop: an installed browser first (Edge is preinstalled on Windows; Chrome/Chromium/Edge
        on Linux if present), otherwise Playwright's Chromium, downloaded once on first use."""
        s = self.settings
        channels = [s.browser_channel] if s.browser_channel else []
        if s.desktop_mode:
            channels += ["msedge", "chrome"]
        errors = []
        for channel in dict.fromkeys(channels):
            try:
                browser = pw.chromium.launch(headless=True, channel=channel)
                self.last_browser = channel
                return browser
            except Exception as exc:
                errors.append(f"{channel}: {exc.__class__.__name__}")
        if s.desktop_mode:  # Chromium from the Linux distribution
            import shutil

            for name in ("chromium", "chromium-browser"):
                path = shutil.which(name)
                if path:
                    try:
                        browser = pw.chromium.launch(headless=True, executable_path=path)
                        self.last_browser = path
                        return browser
                    except Exception as exc:
                        errors.append(f"{name}: {exc.__class__.__name__}")
        self.last_browser = "playwright-chromium"
        linux_desktop = s.desktop_mode and sys.platform.startswith("linux")
        try:
            try:
                return pw.chromium.launch(headless=True)
            except Exception as exc:
                missing = "Executable doesn't exist" in str(exc) or "playwright install" in str(exc)
                if not (s.desktop_mode and missing):
                    raise
                if not install_playwright_chromium():
                    raise RuntimeError("Chromium could not be downloaded (see logs/app.log)") from None
                self.last_browser = "playwright-chromium (downloaded)"
                return pw.chromium.launch(headless=True)
        except RuntimeError:
            raise
        except Exception as exc:
            if linux_desktop:
                # Usually missing system libraries on a minimal Linux server.
                raise RuntimeError(LINUX_DEPS_HINT) from None
            if errors:
                raise RuntimeError("no browser available (" + ", ".join(errors) + f"; bundled: {str(exc).splitlines()[0][:120]})") from None
            raise

    def render(self, url: str, wait_ms: int = 2500) -> FetchResult:
        """Render a page with Playwright (only when enabled). Robots and throttling still apply."""
        result = FetchResult(url=url)
        if not self.settings.enable_playwright:
            result.error = "playwright_disabled"
            return result
        if not self.allowed(url):
            result.blocked_by_robots = True
            result.error = "robots_disallowed"
            return result
        self._throttle.wait(urlsplit(url).netloc, self.crawl_delay(url))
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as pw:
                browser = self._launch_browser(pw)
                try:
                    page = browser.new_page(user_agent=self.user_agent, locale="ja-JP")
                    # "networkidle" never fires on pages with continuous analytics traffic.
                    resp = page.goto(url, timeout=int(self.settings.request_timeout * 3000), wait_until="load")
                    page.wait_for_timeout(wait_ms)
                    for _ in range(5):  # trigger lazy-loaded listings
                        page.mouse.wheel(0, 4000)
                        page.wait_for_timeout(500)
                    result.status_code = resp.status if resp else None
                    result.final_url = page.url
                    result.text = page.content()
                    result.content_type = "text/html"
                    if result.status_code and result.status_code >= 400:
                        result.error = f"http_{result.status_code}"
                finally:
                    browser.close()
        except Exception as exc:
            first = (str(exc).strip().splitlines() or [""])[0][:200]
            result.error = f"render_error: {exc.__class__.__name__}" + (f": {first}" if first else "")
            log.warning("render failed for %s: %s", url, result.error)
        return result


LINUX_DEPS_HINT = (
    "Chromium cannot start (system libraries missing?). Install Google Chrome, or run once: "
    "sudo ./JPStoreDiscovery --install-browser-deps"
)


# ---------------------------------------------------------------------- desktop browser download
_install_lock = threading.Lock()
_install_result: bool | None = None


def install_playwright_chromium() -> bool:
    """Desktop mode without an installed browser (typical on Linux): download Playwright's
    headless Chromium once into PLAYWRIGHT_BROWSERS_PATH (the app's data folder)."""
    global _install_result
    with _install_lock:
        if _install_result is not None:
            return _install_result
        import subprocess

        from playwright._impl._driver import compute_driver_executable, get_driver_env

        log.warning("no browser found; downloading Chromium for Playwright (one time, about 300 MB)")
        print("ブラウザ（Chromium）を初回のみダウンロードしています… / Downloading Chromium (first use only)...", flush=True)
        try:
            node, cli = compute_driver_executable()
            proc = subprocess.run(
                [node, cli, "install", "chromium-headless-shell"],
                env=get_driver_env(), capture_output=True, text=True, timeout=900,
            )
            _install_result = proc.returncode == 0
            if not _install_result:
                log.error("Chromium download failed: %s", (proc.stderr or proc.stdout)[-2000:])
        except Exception:
            log.exception("Chromium download failed")
            _install_result = False
        return _install_result

