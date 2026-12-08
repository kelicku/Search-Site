"""Browser selection for JavaScript rendering, with a fake Playwright (no real browser)."""

import sys

import pytest

from app.config import Settings
from app.http import fetcher as fetcher_mod
from app.http.fetcher import PoliteFetcher


class FakeChromium:
    def __init__(self, works=(), bundled_error=None):
        self.works = set(works)  # channels that launch
        self.bundled_error = bundled_error
        self.calls = []

    def launch(self, headless=True, channel=None, executable_path=None):
        self.calls.append(channel or executable_path or "bundled")
        if channel:
            if channel in self.works:
                return f"browser:{channel}"
            raise Exception(f"{channel} not installed")
        if executable_path:
            raise Exception("broken")
        if self.bundled_error:
            raise self.bundled_error
        return "browser:bundled"


class FakePW:
    def __init__(self, chromium):
        self.chromium = chromium


def make(desktop: bool, channel: str = "") -> PoliteFetcher:
    return PoliteFetcher(Settings(desktop_mode=desktop, browser_channel=channel, redis_url=""), use_redis=False)


def test_render_is_available():
    assert callable(getattr(PoliteFetcher, "render"))


def test_server_mode_uses_bundled_chromium_only():
    pw = FakePW(FakeChromium())
    assert make(False)._launch_browser(pw) == "browser:bundled"
    assert pw.chromium.calls == ["bundled"]


def test_server_mode_keeps_original_error():
    pw = FakePW(FakeChromium(bundled_error=ValueError("boom")))
    with pytest.raises(ValueError):
        make(False)._launch_browser(pw)


def test_desktop_prefers_configured_edge():
    f = make(True, "msedge")
    assert f._launch_browser(FakePW(FakeChromium(works={"msedge", "chrome"}))) == "browser:msedge"
    assert f.last_browser == "msedge"


def test_desktop_falls_back_to_chrome():
    f = make(True, "msedge")
    assert f._launch_browser(FakePW(FakeChromium(works={"chrome"}))) == "browser:chrome"


def test_desktop_downloads_chromium_when_none_installed(monkeypatch):
    calls = []

    class Chromium(FakeChromium):
        def launch(self, headless=True, channel=None, executable_path=None):
            if not channel and not executable_path and not calls:
                raise Exception("Executable doesn't exist at /x/chrome-headless-shell")
            return super().launch(headless, channel, executable_path)

    monkeypatch.setattr(fetcher_mod, "install_playwright_chromium", lambda: calls.append(1) or True)
    monkeypatch.setattr("shutil.which", lambda name: None)
    f = make(True)
    assert f._launch_browser(FakePW(Chromium())) == "browser:bundled"
    assert calls == [1] and "downloaded" in f.last_browser


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux-only hint")
def test_desktop_linux_missing_libraries_gives_hint(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    pw = FakePW(FakeChromium(bundled_error=Exception("Target page, context or browser has been closed")))
    with pytest.raises(RuntimeError, match="install-browser-deps"):
        make(True)._launch_browser(pw)
