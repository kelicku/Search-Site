"""Celery application and background tasks."""

from __future__ import annotations

import logging

from celery import Celery
from celery.signals import worker_process_init

from app.config import get_settings

settings = get_settings()
log = logging.getLogger(__name__)

celery_app = Celery("jpdisc", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Tokyo",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.worker.run_discovery": {"queue": "discovery"},
        "app.worker.extract_contacts": {"queue": "contacts"},
    },
    task_always_eager=settings.celery_eager,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
)


@worker_process_init.connect
def _reset_db_pool(**_):
    # Each forked worker process needs its own DB connections.
    from app.db import engine

    engine.dispose(close=False)


@celery_app.task(name="app.worker.run_discovery", bind=True, max_retries=0)
def run_discovery(self, job_id: int) -> None:
    from app.services.app_settings import apply_overrides
    from app.services.discovery import run_discovery_job

    apply_overrides()  # API keys edited in the UI
    run_discovery_job(job_id, enqueue_contacts=lambda wid: extract_contacts.delay(wid))


@celery_app.task(name="app.worker.extract_contacts", bind=True, max_retries=2, default_retry_delay=60, rate_limit="30/m")
def extract_contacts(self, website_id: int) -> str | None:
    from app.services.contacts import extract_contacts_for_website

    return extract_contacts_for_website(website_id)
