import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import connectors  # noqa: F401  (registers connectors)
from app.api import jobs, sources, websites
from app.config import get_settings
from app.db import Base, SessionLocal, engine
from app.seed import seed_sources

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


def init_db() -> None:
    # Serialise schema creation/seed across concurrently starting processes.
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(724001)"))
        Base.metadata.create_all(conn)
    with SessionLocal() as db:
        added = seed_sources(db)
        if added:
            logging.getLogger(__name__).info("seeded %d discovery sources", added)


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
app.include_router(sources.router)
app.include_router(jobs.router)
app.include_router(websites.router)


@app.get("/api/health")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}
