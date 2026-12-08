"""Background task dispatch.

Server mode: Celery workers (Redis broker).
Desktop mode (single-file Windows build): thread pools inside the application process.
Callers use only submit_discovery / submit_contacts and never import Celery directly.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from app.config import get_settings

log = logging.getLogger(__name__)

_lock = threading.Lock()
_pools: dict[str, ThreadPoolExecutor] = {}


def _pool(name: str, workers: int) -> ThreadPoolExecutor:
    with _lock:
        if name not in _pools:
            _pools[name] = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=name)
        return _pools[name]


def _run_safely(fn, *args) -> None:
    try:
        fn(*args)
    except Exception:  # pragma: no cover - logged, never kills the pool
        log.exception("background task %s%r failed", getattr(fn, "__name__", fn), args)


def _desktop_discovery(job_id: int) -> None:
    from app.services.app_settings import apply_overrides
    from app.services.discovery import run_discovery_job

    apply_overrides()
    run_discovery_job(job_id, enqueue_contacts=submit_contacts)


def _desktop_contacts(website_id: int) -> None:
    from app.services.contacts import extract_contacts_for_website

    extract_contacts_for_website(website_id)


def submit_discovery(job_id: int) -> str | None:
    """Queue a discovery job. Returns the Celery task id in server mode."""
    if get_settings().desktop_mode:
        _pool("discovery", 3).submit(_run_safely, _desktop_discovery, job_id)
        return None
    from app.worker import run_discovery

    return run_discovery.delay(job_id).id


def submit_contacts(website_id: int) -> None:
    """Queue contact extraction for one website."""
    if get_settings().desktop_mode:
        _pool("contacts", 4).submit(_run_safely, _desktop_contacts, website_id)
        return
    from app.worker import extract_contacts

    extract_contacts.delay(website_id)
