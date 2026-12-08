"""URL validation and normalisation helpers."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

# Hosts that are never store websites (social networks, search engines, CDNs, ...).
EXCLUDED_HOST_SUFFIXES = (
    "facebook.com", "fb.com", "twitter.com", "x.com", "instagram.com", "youtube.com", "youtu.be",
    "line.me", "lin.ee", "tiktok.com", "pinterest.com", "pinterest.jp", "linkedin.com",
    "google.com", "google.co.jp", "googleapis.com", "gstatic.com", "goo.gl", "g.page",
    "googletagmanager.com", "doubleclick.net", "apple.com", "microsoft.com", "w3.org",
    "wikipedia.org", "schema.org", "adobe.com", "cloudflare.com", "jsdelivr.net", "unpkg.com",
    "typekit.net", "fontawesome.com", "privacymark.jp", "jipdec.or.jp", "hubspot.com",
    "onetrust.com", "vimeo.com", "note.com", "prtimes.jp", "github.com", "bit.ly",
    "amazonaws.com", "akamaized.net", "website-files.com", "visualwebsiteoptimizer.com",
    "globalsign.com", "digicert.com", "example.com", "example.jp",
)

TRACKING_PARAMS = re.compile(r"^(utm_.*|gclid|fbclid|yclid|_ga|mc_cid|mc_eid|ref|sc_e|scid)$", re.I)


def clean_host(host: str) -> str:
    host = host.strip().strip(".").lower()
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    return host


def is_public_hostname(host: str) -> bool:
    if not host or "." not in host:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_global
    except ValueError:
        pass
    if host.endswith((".local", ".localhost", ".internal", ".invalid", ".test", ".example")):
        return False
    return bool(re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", host))


def is_excluded_host(host: str, extra: tuple[str, ...] | list[str] = ()) -> bool:
    host = host.lower()
    for suffix in (*EXCLUDED_HOST_SUFFIXES, *extra):
        suffix = suffix.lower().lstrip(".")
        if host == suffix or host.endswith("." + suffix):
            return True
    return False


def normalize_url(raw: str | None, base: str | None = None, keep_path: bool = True) -> str | None:
    """Return a canonical absolute http(s) URL or None when the input is not a valid public URL."""
    if not raw:
        return None
    raw = raw.strip().replace("　", "").replace(" ", "")
    if not raw or raw.startswith(("mailto:", "tel:", "javascript:", "#", "data:")):
        return None
    if base:
        raw = urljoin(base, raw)
    if raw.startswith("//"):
        raw = "https:" + raw
    if not re.match(r"^https?://", raw, re.I):
        if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", raw, re.I):
            raw = "https://" + raw
        else:
            return None
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    host = clean_host(parts.hostname or "")
    if scheme not in ("http", "https") or not is_public_hostname(host):
        return None
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    path = parts.path or "/"
    path = re.sub(r"/{2,}", "/", path)
    if re.search(r"/index\.(html?|php)$", path, re.I):
        path = path[: path.rfind("/") + 1]
    query = ""
    if keep_path and parts.query:
        q = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)]
        query = urlencode(q)
    if not keep_path:
        path, query = "/", ""
    return urlunsplit((scheme, netloc, path, query, ""))


def site_root(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, "/", "", ""))


def first_path_segment_url(url: str) -> str:
    """https://www.rakuten.co.jp/shop/item/1 -> https://www.rakuten.co.jp/shop/"""
    p = urlsplit(url)
    segs = [s for s in p.path.split("/") if s]
    path = f"/{segs[0]}/" if segs else "/"
    return urlunsplit((p.scheme, p.netloc, path, "", ""))


def host_of(url: str) -> str:
    return clean_host(urlsplit(url).hostname or "")


def normalized_domain(url: str) -> str:
    host = host_of(url)
    return host[4:] if host.startswith("www.") else host


def url_key(url: str) -> str:
    """Scheme-independent dedupe key: domain (no www) + path (no trailing slash) + query."""
    p = urlsplit(url)
    key = normalized_domain(url) + (p.path.rstrip("/") or "")
    if p.query:
        key += "?" + p.query
    return key.lower()


def same_site(a: str, b: str) -> bool:
    """True when two URLs belong to the same registrable-ish site (cheap heuristic)."""
    ha, hb = normalized_domain(a), normalized_domain(b)
    return ha == hb or ha.endswith("." + hb) or hb.endswith("." + ha)
