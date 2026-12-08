import logging
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text, update

from app import connectors  # noqa: F401  (registers connectors)
from app.api import jobs, settings as settings_api, sources, websites
from app.config import get_settings
from app.i18n import request_lang, tr
from app.db import Base, SessionLocal, engine
from app.models import ContactStatus, DiscoveredWebsite, DiscoveryJob, JobStatus, WebsiteStatus
from app.seed import seed_sources
from app.services.app_settings import apply_overrides

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


def init_db() -> None:
    # Serialise schema creation/seed across concurrently starting processes.
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(724001)"))
        Base.metadata.create_all(conn)
    with SessionLocal() as db:
        added = seed_sources(db)
        if added:
            logging.getLogger(__name__).info("seeded %d discovery sources", added)
        apply_overrides(db)
    if settings.desktop_mode:
        recover_interrupted_work()


def recover_interrupted_work() -> None:
    """Desktop mode: background threads die with the app. Mark jobs that were running when the
    app was closed as interrupted, and queue contact extraction that never ran."""
    from app.tasks import submit_contacts

    with SessionLocal() as db:
        db.execute(
            update(DiscoveryJob)
            .where(DiscoveryJob.status.in_(JobStatus.ACTIVE))
            .values(status=JobStatus.FAILED, message="アプリが終了したため中断されました。もう一度「検索開始」を押してください。",
                    error_message="アプリが終了したため中断されました。")
        )
        db.commit()
        pending = db.scalars(
            select(DiscoveredWebsite.id).where(
                DiscoveredWebsite.contact_status == ContactStatus.PENDING,
                DiscoveredWebsite.status.in_([WebsiteStatus.ACTIVE, WebsiteStatus.NOT_EC]),
            )
        ).all()
    for wid in pending:
        submit_contacts(wid)
    if pending:
        logging.getLogger(__name__).info("re-queued contact extraction for %d websites", len(pending))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="国内ECサイト探索システム API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StarletteHTTPException)
async def translated_http_exception(request: Request, exc: StarletteHTTPException):
    """Error messages are written in Japanese; send them in the requested display language."""
    if isinstance(exc.detail, str):
        exc.detail = tr(exc.detail, request_lang(request))
    return await http_exception_handler(request, exc)


app.include_router(sources.router)
app.include_router(jobs.router)
app.include_router(websites.router)
app.include_router(settings_api.router)


@app.get("/api/health")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


# Desktop build: the exported Next.js site is served by FastAPI itself (one process, one port).
if settings.frontend_dir and Path(settings.frontend_dir, "index.html").is_file():
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
