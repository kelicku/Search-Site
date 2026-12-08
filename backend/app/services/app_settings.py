"""Settings that administrators edit in the UI (API keys, crawler identity).

Values are stored in the app_settings table and override the environment (.env) values.
Clearing a value in the UI falls back to the environment value again.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import AppSetting

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EditableSetting:
    key: str
    label: str
    group: str
    secret: bool
    help: str = ""
    url: str = ""


EDITABLE: tuple[EditableSetting, ...] = (
    EditableSetting("rakuten_application_id", "楽天 アプリID (applicationId)", "楽天市場", True,
                    "楽天ウェブサービスでアプリを登録すると発行されます。", "https://webservice.rakuten.co.jp/"),
    EditableSetting("rakuten_access_key", "楽天 アクセスキー (accessKey)", "楽天市場", True),
    EditableSetting("rakuten_referer", "楽天 Referer（Webアプリとして登録した場合のみ）", "楽天市場", False,
                    "例: https://example.co.jp/"),
    EditableSetting("yahoo_app_id", "Yahoo! Client ID (appid)", "Yahoo!ショッピング", True,
                    "Yahoo!デベロッパーネットワークでアプリを登録すると発行されます。", "https://developer.yahoo.co.jp/"),
    EditableSetting("gbizinfo_api_token", "gBizINFO APIトークン", "gBizINFO", True,
                    "無料で申請できます。", "https://info.gbiz.go.jp/"),
    EditableSetting("brave_api_key", "Brave Search APIキー", "検索API（どちらか一方）", True,
                    "", "https://brave.com/search/api/"),
    EditableSetting("google_cse_api_key", "Google カスタム検索 APIキー", "検索API（どちらか一方）", True),
    EditableSetting("google_cse_cx", "Google カスタム検索 検索エンジンID (cx)", "検索API（どちらか一方）", False),
    EditableSetting("crawler_user_agent", "クローラー名（User-Agent）", "クローラー", False,
                    "サイト運営者が連絡・識別できるよう、会社名や連絡先URLを含めてください。"),
)
KEYS = {s.key: s for s in EDITABLE}

_lock = threading.Lock()
_env_defaults: dict[str, str] | None = None


def _defaults() -> dict[str, str]:
    global _env_defaults
    if _env_defaults is None:
        s = get_settings()
        _env_defaults = {k: str(getattr(s, k) or "") for k in KEYS}
    return _env_defaults


def apply_overrides(db: Session | None = None) -> None:
    """Load UI-edited values into the shared Settings object."""
    own = db is None
    db = db or SessionLocal()
    try:
        with _lock:
            defaults = _defaults()
            stored = {row.key: row.value for row in db.scalars(select(AppSetting)) if row.key in KEYS}
            settings = get_settings()
            for key in KEYS:
                setattr(settings, key, stored.get(key, defaults[key]))
    except Exception:  # table missing during first start etc.
        log.exception("could not apply UI settings")
    finally:
        if own:
            db.close()


def mask(value: str) -> str:
    if not value:
        return ""
    return "●" * 8 + value[-4:] if len(value) > 8 else "●" * 8


def describe(db: Session, lang: str = "ja") -> list[dict]:
    from app.i18n import tr

    defaults = _defaults()
    stored = {row.key: row.value for row in db.scalars(select(AppSetting))}
    out = []
    for s in EDITABLE:
        if s.key in stored:
            value, origin = stored[s.key], "ui"
        elif defaults[s.key]:
            value, origin = defaults[s.key], "env"
        else:
            value, origin = "", "none"
        out.append({
            "key": s.key,
            "label": tr(s.label, lang),
            "group": tr(s.group, lang),
            "secret": s.secret,
            "help": tr(s.help, lang),
            "url": s.url,
            "is_set": bool(value),
            "value": mask(value) if s.secret else value,
            "origin": origin,
        })
    return out


def update(db: Session, values: dict[str, str | None]) -> None:
    """None = keep, "" = remove the UI value (fall back to the environment), text = set."""
    for key, value in values.items():
        if key not in KEYS or value is None:
            continue
        value = value.strip()
        row = db.get(AppSetting, key)
        if value == "":
            if row:
                db.delete(row)
        elif row:
            row.value = value
        else:
            db.add(AppSetting(key=key, value=value))
    db.commit()
    apply_overrides(db)
