"""Import the whole application, as the packaged exe does at startup.

Catches import-time failures (e.g. a missing time-zone database on Windows) in the unit-test
step instead of in the finished exe.
"""

from zoneinfo import ZoneInfo


def test_app_imports_and_routes():
    from app.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    for p in ("/api/health", "/api/sources", "/api/jobs", "/api/websites", "/api/settings"):
        assert p in paths


def test_japan_time_zone_available():
    from datetime import datetime, timezone

    jst = datetime(2026, 1, 1, tzinfo=timezone.utc).astimezone(ZoneInfo("Asia/Tokyo"))
    assert jst.hour == 9
