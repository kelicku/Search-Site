import csv
import io

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors import get_connector_class
from app.db import get_db
from app.i18n import request_lang, tr
from app.models import ContactStatus, DiscoveredWebsite, DiscoveryJob, DiscoverySource, JobStatus, WebsiteStatus
from app.schemas import JobCreate, JobOut

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20000


def job_out(db: Session, job: DiscoveryJob, with_events: bool = True, lang: str = "ja") -> JobOut:
    out = JobOut.model_validate(job)
    out.source_name = job.source.source_name if job.source else None
    out.message = tr(out.message, lang)
    out.error_message = tr(out.error_message, lang)
    if not with_events:
        out.events = []
    elif lang != "ja":
        out.events = [{**e, "msg": tr(e.get("msg"), lang)} for e in out.events]
    base = select(func.count(DiscoveredWebsite.id)).where(
        DiscoveredWebsite.discovery_job_id == job.id,
        DiscoveredWebsite.status.in_([WebsiteStatus.ACTIVE, WebsiteStatus.NOT_EC]),
    )
    out.contacts_total = db.scalar(base) or 0
    out.contacts_done = db.scalar(base.where(DiscoveredWebsite.contact_status != ContactStatus.PENDING)) or 0
    return out


def _enqueue(db: Session, job: DiscoveryJob) -> None:
    from app.tasks import submit_discovery

    try:
        job.celery_task_id = submit_discovery(job.id)
        db.commit()
    except Exception as exc:
        job.status = JobStatus.FAILED
        job.error_message = job.message = f"バックグラウンド処理を開始できませんでした（Redis/ワーカーを確認してください）: {exc.__class__.__name__}"
        db.commit()
        raise HTTPException(503, job.error_message)


def _check_source(db: Session, source_id: int) -> DiscoverySource:
    src = db.get(DiscoverySource, source_id)
    if not src:
        raise HTTPException(404, "ソースが見つかりません。")
    if not src.enabled:
        raise HTTPException(409, "このソースは無効化されています。")
    if get_connector_class(src.connector_key) is None:
        raise HTTPException(422, f"コネクタ「{src.connector_key}」が登録されていません。")
    active = db.scalar(select(DiscoveryJob.id).where(DiscoveryJob.source_id == src.id, DiscoveryJob.status.in_(JobStatus.ACTIVE)))
    if active:
        raise HTTPException(409, f"このソースは既に検索中です（ジョブ #{active}）。")
    return src


@router.post("", response_model=JobOut, status_code=201)
def start_job(body: JobCreate, db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    src = _check_source(db, body.source_id)
    job = DiscoveryJob(source_id=src.id, status=JobStatus.QUEUED, max_candidates=body.max_candidates,
                       message="検索を開始しました。", events=[], payload={})
    db.add(job)
    db.commit()
    _enqueue(db, job)
    db.refresh(job)
    return job_out(db, job, lang=lang)


@router.post("/import", response_model=JobOut, status_code=201)
async def import_csv(source_id: int = Form(...), file: UploadFile = File(...), db: Session = Depends(get_db),
                     lang: str = Depends(request_lang)):
    src = _check_source(db, source_id)
    cls = get_connector_class(src.connector_key)
    if "csv_import" not in cls.supported_methods:
        raise HTTPException(422, "このソースはCSVインポートに対応していません。")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "ファイルサイズは5MBまでです。")
    text = None
    for enc in ("utf-8-sig", "cp932", "euc_jp"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise HTTPException(422, "文字コードを判別できません（UTF-8 または Shift_JIS のCSVを使用してください）。")
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for i, row in enumerate(reader):
        if i >= MAX_ROWS:
            break
        rows.append({(k or "").strip(): (v or "").strip() for k, v in row.items() if k})
    if not rows:
        raise HTTPException(422, "CSVにデータ行がありません。1行目はヘッダー（例: website_url, store_name）にしてください。")
    job = DiscoveryJob(source_id=src.id, status=JobStatus.QUEUED, message="検索を開始しました。", events=[],
                       payload={"rows": rows, "filename": file.filename})
    # force the csv_import method for this run
    job.payload["force_methods"] = ["csv_import"]
    db.add(job)
    db.commit()
    _enqueue(db, job)
    db.refresh(job)
    return job_out(db, job, lang=lang)


@router.get("", response_model=list[JobOut])
def list_jobs(
    source_id: int | None = None,
    limit: int = Query(50, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    lang: str = Depends(request_lang),
):
    q = select(DiscoveryJob).order_by(DiscoveryJob.id.desc()).offset(offset).limit(limit)
    if source_id:
        q = q.where(DiscoveryJob.source_id == source_id)
    return [job_out(db, j, with_events=False, lang=lang) for j in db.scalars(q)]


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    job = db.get(DiscoveryJob, job_id)
    if not job:
        raise HTTPException(404, "ジョブが見つかりません。")
    return job_out(db, job, lang=lang)


@router.post("/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: int, db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    job = db.get(DiscoveryJob, job_id)
    if not job:
        raise HTTPException(404, "ジョブが見つかりません。")
    if job.status == JobStatus.QUEUED:
        job.status = JobStatus.CANCELLED
        job.message = "検索を中止しました。"
    elif job.status == JobStatus.RUNNING:
        job.status = JobStatus.CANCELLING
        job.message = "中止しています…"
    db.commit()
    return job_out(db, job, lang=lang)
