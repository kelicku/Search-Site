"""Entry point of the single-file Windows build (JPStoreDiscovery.exe).

Double-click: start the app, open the browser, keep running until this window is closed.
Everything (database, settings, logs) lives in %LOCALAPPDATA%\\JPStoreDiscovery.

    JPStoreDiscovery.exe                 normal start
    JPStoreDiscovery.exe --self-test     start, check everything, exit 0/1 (used by the build)
    JPStoreDiscovery.exe --self-test --with-job   ... and run a small real discovery job

Linux only, when no Chrome/Chromium/Edge is installed:
    ./JPStoreDiscovery --install-browser             download Chromium now (otherwise on first use)
    sudo ./JPStoreDiscovery --install-browser-deps   install the system libraries Chromium needs
"""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

APP_NAME = "JPStoreDiscovery"
PREFERRED_PORT = 18765


# ---------------------------------------------------------------------------- paths
def bundle_dir() -> Path:
    """Folder with the bundled files (PyInstaller unpacks to sys._MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def data_dir() -> Path:
    if os.environ.get("JPDISC_DATA_DIR"):
        d = Path(os.environ["JPDISC_DATA_DIR"])
    elif os.name == "nt":
        d = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP_NAME
    else:
        d = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def frontend_dir() -> Path | None:
    for cand in (bundle_dir() / "frontend", Path(__file__).resolve().parent.parent / "frontend" / "out"):
        if (cand / "index.html").is_file():
            return cand
    return None


# ---------------------------------------------------------------------------- settings
def load_or_create_settings(ddir: Path) -> dict[str, str]:
    """settings.env in the data folder. Only the admin token is created automatically;
    API keys are entered on the 設定 page in the app."""
    path = ddir / "settings.env"
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip().upper()] = v.strip()
    if not values.get("ADMIN_TOKEN"):
        values["ADMIN_TOKEN"] = secrets.token_urlsafe(24)
        lines = [
            "# 国内ECサイト探索システム の設定ファイル / settings file",
            "# APIキーはアプリの「設定」画面から入力できます。 API keys are entered on the 設定 page.",
            "# ここに書いた値は環境変数と同じ扱いです（例: PER_HOST_DELAY=3）。",
        ] + [f"{k}={v}" for k, v in values.items()]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return values


def configure_environment(ddir: Path) -> dict[str, str]:
    user = load_or_create_settings(ddir)
    db_path = (ddir / "jpdisc.db").as_posix()
    env = {
        "DESKTOP_MODE": "true",
        "DATABASE_URL": f"sqlite:///{db_path}",
        "REDIS_URL": "",  # request throttling runs in-process
        "ENABLE_PLAYWRIGHT": "true",
        "BROWSER_CHANNEL": "msedge" if os.name == "nt" else "",
        "CRAWLER_USER_AGENT": "JPStoreDiscoveryBot/1.0",
    }
    env.update(user)  # settings.env may override anything above
    fdir = frontend_dir()
    if fdir:
        env["FRONTEND_DIR"] = str(fdir)
    os.environ.update(env)
    # Where Playwright's Chromium is downloaded if no browser is installed (mainly Linux).
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ddir / "browsers"))
    # pydantic-settings also reads ".env" from the working directory; keep that inside our folder.
    os.chdir(ddir)
    return env


def setup_logging(ddir: Path, verbose: bool) -> Path:
    logs = ddir / "logs"
    logs.mkdir(exist_ok=True)
    log_file = logs / "app.log"
    handler = logging.handlers.RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    if verbose:
        console = logging.StreamHandler()
        console.setLevel(logging.INFO)
        root.addHandler(console)
    return log_file


# ---------------------------------------------------------------------------- ports / instance
def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def choose_port(preferred: int) -> int:
    for p in range(preferred, preferred + 50):
        if port_free(p):
            return p
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def healthy(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def running_instance(ddir: Path) -> int | None:
    try:
        port = int(json.loads((ddir / "instance.json").read_text())["port"])
    except Exception:
        return None
    return port if healthy(port) else None


# ---------------------------------------------------------------------------- server
def start_server(port: int):
    import uvicorn

    from app.main import app

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, access_log=False,
                            loop="asyncio", http="h11", ws="none", lifespan="on")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="uvicorn", daemon=True)
    thread.start()
    return server, thread


def wait_healthy(port: int, thread: threading.Thread, seconds: float = 90) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if healthy(port):
            return True
        if not thread.is_alive():
            return False
        time.sleep(0.3)
    return False


def has_display() -> bool:
    """False on a Linux server without a desktop (e.g. a VPS over SSH)."""
    if os.name == "nt" or sys.platform == "darwin":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def banner(url: str, token: str, ddir: Path, port: int) -> None:
    line = "=" * 64
    print(line)
    print("  国内ECサイト探索システム  /  Japanese EC Website Discovery")
    print(line)
    print(f"  ブラウザで開くアドレス / Address :  {url}")
    print(f"  管理者トークン / Admin token      :  {token}")
    print(f"  データの保存先 / Data folder      :  {ddir}")
    print()
    if has_display():
        print("  ブラウザが自動で開きます。閉じてしまった場合は上のアドレスを開いてください。")
        print("  The browser opens automatically. If you close it, open the address above.")
    else:
        print("  画面のないサーバーで起動しています。お使いのパソコンで次を実行し、上のアドレスを開いてください:")
        print("  Running on a server without a screen. On your own computer run, then open the address above:")
        print(f"     ssh -L {port}:127.0.0.1:{port} <user>@<this-server>")
    print()
    if os.name == "nt":
        print("  ★ このウィンドウを閉じると、アプリが終了します。")
        print("  ★ Closing this window stops the app.")
    else:
        print("  ★ 終了するには Ctrl+C を押すか、このウィンドウを閉じてください。")
        print("  ★ Press Ctrl+C or close this terminal to stop the app.")
    print(line, flush=True)


def fail_and_wait(msg: str, log_file: Path | None) -> None:
    print()
    print("XX 起動できませんでした / Could not start:", msg)
    if log_file:
        print(f"   詳細 / Details: {log_file}")
    try:
        input("\nEnterキーを押すと閉じます / Press Enter to close ")
    except Exception:
        pass
    os._exit(1)


# ---------------------------------------------------------------------------- self-test
def self_test(port: int, token: str, with_job: bool) -> int:
    """Exercise the packaged app end to end. Used by the Windows build pipeline."""
    base = f"http://127.0.0.1:{port}"
    ok = True

    def call(path, method="GET", body=None, admin=False, timeout=60):
        req = urllib.request.Request(base + path, method=method)
        if body is not None:
            req.data = json.dumps(body).encode()
            req.add_header("Content-Type", "application/json")
        if admin:
            req.add_header("X-Admin-Token", token)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw and "json" in r.headers.get("Content-Type", "") else raw)

    def check(name, fn):
        nonlocal ok
        try:
            detail = fn()
            print(f"[PASS] {name}{': ' + str(detail) if detail else ''}", flush=True)
        except Exception as exc:
            ok = False
            print(f"[FAIL] {name}: {exc!r}", flush=True)

    def sources():
        st, data = call("/api/sources")
        assert st == 200 and len(data) >= 30, f"{len(data)} sources"
        return f"{len(data)} sources"

    def frontend():
        for page in ("/", "/jobs/", "/sources/", "/settings/"):
            st, data = call(page)
            assert st == 200 and b"<html" in data[:2000].lower(), page
        return "dashboard, jobs, sources, settings pages served"

    def settings_api():
        st, _ = call("/api/settings", "PUT", {"values": {"brave_api_key": "selftest-key-1234"}}, admin=True)
        st, data = call("/api/settings", admin=True)
        item = next(i for i in data if i["key"] == "brave_api_key")
        assert item["is_set"] and item["value"].endswith("1234") and "selftest" not in item["value"], item
        call("/api/settings", "PUT", {"values": {"brave_api_key": ""}}, admin=True)
        return "save / mask / clear"

    def browser():
        from app.http.fetcher import PoliteFetcher

        fetcher = PoliteFetcher()
        res = fetcher.render("https://example.com/", wait_ms=200)
        assert res.text and "Example Domain" in res.text, res.error
        return f"rendered with {getattr(fetcher, 'last_browser', '?')}"

    def search_csv():
        st, data = call("/api/websites?q=100%25_test&page=1&page_size=5")
        assert st == 200, st
        st, data = call("/api/websites/export.csv")
        assert st == 200 and data[:3] == b"\xef\xbb\xbf", "BOM"
        return "search with % and _, CSV with BOM"

    def job():
        st, srcs = call("/api/sources")
        src = next(s for s in srcs if s["source_name"].lower().startswith("makeshop"))
        st, j = call("/api/jobs", "POST", {"source_id": src["id"], "max_candidates": 3})
        jid = j["id"]
        deadline = time.time() + 420
        while time.time() < deadline:
            st, j = call(f"/api/jobs/{jid}")
            if j["status"] in ("completed", "failed", "cancelled") and j["contacts_done"] >= j["contacts_total"]:
                break
            time.sleep(3)
        assert j["status"] == "completed", f"{j['status']}: {j.get('message')}"
        st, page = call(f"/api/websites?job_id={jid}&page=1&page_size=10")
        emails = sum(1 for w in page["items"] if w.get("email_address"))
        return f"MakeShop job: {j['total_new']} new, {j['total_duplicates']} duplicate, contacts {j['contacts_done']}/{j['contacts_total']}, {emails} with email"

    check("API and source catalog", sources)
    check("frontend pages", frontend)
    check("settings page API", settings_api)
    check("search and CSV export", search_csv)
    check("browser (Playwright)", browser)
    if with_job:
        check("real discovery job", job)
    print("SELF-TEST " + ("PASSED" if ok else "FAILED"), flush=True)
    return 0 if ok else 1


# ---------------------------------------------------------------------------- browser setup (CLI)
def browser_setup(deps: bool) -> int:
    import subprocess

    from playwright._impl._driver import compute_driver_executable, get_driver_env

    node, cli = compute_driver_executable()
    env = get_driver_env()
    if deps:
        # Run as root; uses apt on Debian/Ubuntu.
        cmd = [node, cli, "install-deps", "chromium-headless-shell"]
    else:
        env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(data_dir() / "browsers"))
        cmd = [node, cli, "install", "chromium-headless-shell"]
    return subprocess.call(cmd, env=env)


# ---------------------------------------------------------------------------- main
def main() -> None:
    parser = argparse.ArgumentParser(prog=APP_NAME)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--with-job", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--install-browser", action="store_true", help="download Chromium for JS-rendered sources")
    parser.add_argument("--install-browser-deps", action="store_true", help="install Chromium's system libraries (Linux, run with sudo)")
    args = parser.parse_args()
    # Japanese output must never crash the app, e.g. when the output is redirected on an
    # English-locale Windows (cp1252).
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if args.install_browser or args.install_browser_deps:
        sys.exit(browser_setup(args.install_browser_deps))

    ddir = data_dir()
    log_file = None
    try:
        log_file = setup_logging(ddir, args.verbose or args.self_test)
        if not args.self_test:
            port = running_instance(ddir)
            if port:  # already running: just open the browser
                print("すでに起動しています。 / Already running:", f"http://localhost:{port}/")
                if has_display():
                    webbrowser.open(f"http://localhost:{port}/")
                time.sleep(2)
                return
        env = configure_environment(ddir)
        port = choose_port(PREFERRED_PORT)
        print("起動しています… / Starting...", flush=True)
        server, thread = start_server(port)
        if not wait_healthy(port, thread):
            fail_and_wait("サーバーが応答しません / the server did not respond", log_file)
    except Exception as exc:
        logging.getLogger(__name__).exception("startup failed")
        fail_and_wait(f"{exc.__class__.__name__}: {exc}", log_file)
        return

    if args.self_test:
        code = self_test(port, env["ADMIN_TOKEN"], args.with_job)
        server.should_exit = True
        os._exit(code)

    (ddir / "instance.json").write_text(json.dumps({"port": port, "pid": os.getpid()}))
    url = f"http://localhost:{port}/"
    banner(url, env["ADMIN_TOKEN"], ddir, port)
    if not args.no_browser and has_display():
        # The token travels in the URL fragment (never sent to the server or logged) and is
        # stored by the page, so the administrator screens work without typing it.
        webbrowser.open(f"{url}#admin_token={env['ADMIN_TOKEN']}")
    try:
        while thread.is_alive():
            thread.join(1)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            (ddir / "instance.json").unlink()
        except OSError:
            pass
        os._exit(0)  # do not wait for background crawls; they resume/recover on next start


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    main()
