from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.config import get_settings
from app.connectors import METHODS, REGISTRY, get_connector_class
from app.connectors.base import method_requirement
from app.db import get_db
from app.models import ConnectionType, DiscoveryJob, DiscoverySource, JobStatus, SourceCategory
from app.platforms.detector import ALL_PLATFORM_NAMES
from app.schemas import SourceCreate, SourceOut, SourceUpdate

router = APIRouter(prefix="/api", tags=["sources"])

CATEGORY_LABELS = {
    SourceCategory.EC_PLATFORM: "国内ECプラットフォーム",
    SourceCategory.MARKETPLACE: "国内ECモール",
    SourceCategory.DIRECTORY: "ウェブサイト探索ディレクトリ",
}
CONNECTION_TYPE_LABELS = {
    ConnectionType.SHOWCASE_CRAWL: "公式導入事例ページ",
    ConnectionType.OFFICIAL_API: "公式API",
    ConnectionType.PUBLIC_DATASET: "公開データセット",
    ConnectionType.SITEMAP_DIRECTORY: "公開ディレクトリ（サイトマップ）",
    ConnectionType.SEARCH_API: "検索API",
    ConnectionType.MANUAL_IMPORT: "CSVインポート",
    ConnectionType.COMPOSITE: "複合",
}


def source_out(src: DiscoverySource) -> SourceOut:
    out = SourceOut.model_validate(src)
    cls = get_connector_class(src.connector_key)
    if cls is None:
        out.availability = [f"コネクタ「{src.connector_key}」は登録されていません。"]
        return out
    cfg = cls.effective_config(src.config)
    settings = get_settings()
    requested = cfg.get("methods") or list(cls.supported_methods)
    methods = [m for m in requested if m in cls.supported_methods and m in METHODS]
    out.methods = methods
    out.connector_label = cls.label
    out.platform = cfg.get("platform") or cls.platform
    runnable = [m for m in methods if m == "csv_import" or method_requirement(m, settings, cfg.get(m, {}), {}) is None]
    if not runnable:
        out.availability = [p for m in methods if (p := method_requirement(m, settings, cfg.get(m, {}), {}))] or [
            "利用可能な取得方法が設定されていません。"
        ]
    return out


@router.get("/meta")
def meta():
    return {
        "categories": CATEGORY_LABELS,
        "connection_types": CONNECTION_TYPE_LABELS,
        "connectors": [c.describe() for c in REGISTRY.values()],
        "methods": {k: v[0] for k, v in METHODS.items()},
        "desktop": get_settings().desktop_mode,
        "platforms": ALL_PLATFORM_NAMES,
    }


@router.get("/sources", response_model=list[SourceOut])
def list_sources(include_disabled: bool = Query(False), db: Session = Depends(get_db)):
    q = select(DiscoverySource).order_by(DiscoverySource.sort_order, DiscoverySource.id)
    if not include_disabled:
        q = q.where(DiscoverySource.enabled.is_(True))
    return [source_out(s) for s in db.scalars(q)]


@router.get("/sources/{source_id}", response_model=SourceOut)
def get_source(source_id: int, db: Session = Depends(get_db)):
    src = db.get(DiscoverySource, source_id)
    if not src:
        raise HTTPException(404, "ソースが見つかりません。")
    return source_out(src)


@router.post("/admin/check", dependencies=[Depends(require_admin)])
def admin_check():
    return {"ok": True}


@router.post("/sources", response_model=SourceOut, status_code=201, dependencies=[Depends(require_admin)])
def create_source(body: SourceCreate, db: Session = Depends(get_db)):
    if body.connector_key not in REGISTRY:
        raise HTTPException(422, f"不明なコネクタです: {body.connector_key}")
    src = DiscoverySource(**body.model_dump(), state={})
    db.add(src)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "同じ名前のソースが既に存在します。")
    db.refresh(src)
    return source_out(src)


@router.put("/sources/{source_id}", response_model=SourceOut, dependencies=[Depends(require_admin)])
def update_source(source_id: int, body: SourceUpdate, db: Session = Depends(get_db)):
    src = db.get(DiscoverySource, source_id)
    if not src:
        raise HTTPException(404, "ソースが見つかりません。")
    data = body.model_dump(exclude_unset=True)
    reset = data.pop("reset_state", False)
    if "connector_key" in data and data["connector_key"] not in REGISTRY:
        raise HTTPException(422, f"不明なコネクタです: {data['connector_key']}")
    if "source_category" in data and data["source_category"] not in SourceCategory.ALL:
        raise HTTPException(422, "source_category が不正です。")
    if "connection_type" in data and data["connection_type"] not in ConnectionType.ALL:
        raise HTTPException(422, "connection_type が不正です。")
    for k, v in data.items():
        setattr(src, k, v.upper() if k == "country" and v else v)
    if reset:
        src.state = {}
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "同じ名前のソースが既に存在します。")
    db.refresh(src)
    return source_out(src)


@router.delete("/sources/{source_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_source(source_id: int, db: Session = Depends(get_db)):
    src = db.get(DiscoverySource, source_id)
    if not src:
        raise HTTPException(404, "ソースが見つかりません。")
    active = db.scalar(select(DiscoveryJob.id).where(DiscoveryJob.source_id == source_id, DiscoveryJob.status.in_(JobStatus.ACTIVE)))
    if active:
        raise HTTPException(409, "実行中の検索があるため削除できません。")
    db.delete(src)
    db.commit()
