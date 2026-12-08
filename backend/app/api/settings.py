from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db import get_db
from app.i18n import request_lang
from app.services import app_settings

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_admin)])


class SettingsUpdate(BaseModel):
    # None = unchanged, "" = clear (fall back to the environment value), text = set
    values: dict[str, str | None]


@router.get("")
def get_settings_list(db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    return app_settings.describe(db, lang)


@router.put("")
def update_settings(body: SettingsUpdate, db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    app_settings.update(db, body.values)
    return app_settings.describe(db, lang)
