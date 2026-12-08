"""Discovery pipeline: connector -> normalise -> dedupe -> verify -> detect platform -> save."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.config import get_settings
from app.connectors import get_connector_class
from app.connectors.base import Candidate, ConnectorContext
from app.db import SessionLocal
from app.http.fetcher import FetchResult, PoliteFetcher
from app.models import DiscoveredWebsite, DiscoveryJob, DiscoverySource, JobStatus, WebsiteStatus
from app.platforms.detector import Detection, detect_platform, resolve_platform
from app.urls import host_of, is_excluded_host, normalize_url, normalized_domain, same_site, site_root, url_key

log = logging.getLogger(__name__)

BATCH = 16
NEW_TARGET_SCAN_FACTOR = 30  # candidates examined per requested new site, at most
MAX_SCAN = 20000
MAX_EVENTS = 300


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JobTracker:
    """Keeps job counters/progress in the DB, throttling writes."""

    def __init__(self, db: Session, job: DiscoveryJob):
        self.db = db
        self.job = job
        self._last_flush = 0.0
        self._last_stop_check = 0.0
        self._stop = False

    def event(self, level: str, msg: str) -> None:
        log.info("job %s [%s] %s", self.job.id, level, msg)
        events = list(self.job.events or [])
        events.append({"t": utcnow().isoformat(), "level": level, "msg": msg})
        self.job.events = events[-MAX_EVENTS:]
        flag_modified(self.job, "events")
        self.flush(force=True)

    def message(self, msg: str) -> None:
        self.job.message = msg
        self.flush()

    def flush(self, force: bool = False) -> None:
        now = time.monotonic()
        if force or now - self._last_flush > 1.5:
            self.db.commit()
            self._last_flush = now

    def should_stop(self) -> bool:
        if self._stop:
            return True
        now = time.monotonic()
        if now - self._last_stop_check > 3:
            self._last_stop_check = now
            status = self.db.execute(
                select(DiscoveryJob.status).where(DiscoveryJob.id == self.job.id).execution_options(populate_existing=True)
            ).scalar_one_or_none()
            self._stop = status in (JobStatus.CANCELLING, JobStatus.CANCELLED)
        return self._stop


@dataclass
class Verified:
    candidate: Candidate
    url: str
    fetch: FetchResult
    detection: Detection
    title: str | None


def _page_title(html: str) -> str | None:
    if not html:
        return None
    soup = BeautifulSoup(html[:300_000], "lxml")
    og = soup.find("meta", attrs={"property": "og:site_name"})
    if og and og.get("content"):
        return og["content"].strip()[:200]
    if soup.title and soup.title.string:
        t = re.split(r"\s*[|｜\-–—:：]\s*", soup.title.string.strip())
        t = [x for x in t if x and not re.search(r"(TOP|トップ|ホーム|HOME|公式通販|オンラインショップ)$", x, re.I)] or t
        return t[0][:200] if t and t[0] else None
    return None


def verify(fetcher: PoliteFetcher, cand: Candidate, url: str) -> Verified:
    res = fetcher.get(url)
    final = url
    if res.ok and res.final_url:
        nf = normalize_url(res.final_url)
        if nf:
            # host-root candidates follow redirects to the store's canonical home
            final = site_root(nf) if url == site_root(url) else (nf if same_site(nf, url) else url)
    html = res.text if res.ok and res.is_html else ""
    detection = detect_platform(final, html, res.headers, res.cookies)
    return Verified(cand, final, res, detection, _page_title(html))


def run_discovery_job(job_id: int, enqueue_contacts: Callable[[int], None] | None = None) -> None:
    settings = get_settings()
    db = SessionLocal()
    try:
        job = db.get(DiscoveryJob, job_id)
        if job is None or job.status not in (JobStatus.QUEUED, JobStatus.RUNNING):
            return
        source = db.get(DiscoverySource, job.source_id) if job.source_id else None
        tracker = JobTracker(db, job)
        job.status = JobStatus.RUNNING
        job.started_at = utcnow()
        job.message = "検索を開始しました。"
        tracker.event("info", "検索を開始しました。")

        if source is None:
            _finish(db, job, JobStatus.FAILED, "ソースが見つかりません。", error=True)
            return
        cls = get_connector_class(source.connector_key)
        if cls is None:
            _finish(db, job, JobStatus.FAILED, f"コネクタ「{source.connector_key}」が登録されていません。", error=True)
            return

        config = cls.effective_config(source.config)
        if (job.payload or {}).get("force_methods"):
            config["methods"] = list(job.payload["force_methods"])
        state = dict(source.state or {})
        fetcher = PoliteFetcher(settings)
        ctx = ConnectorContext(
            fetcher=fetcher,
            settings=settings,
            config=config,
            source_id=source.id,
            source_name=source.source_name,
            source_url=source.source_url,
            state=state,
            payload=job.payload or {},
            log=lambda level, msg: tracker.event(level, msg),
            should_stop=tracker.should_stop,
        )
        connector = cls(ctx)
        problems = connector.requirements()
        if problems:
            msg = " / ".join(problems)
            source.last_checked_at = utcnow()
            source.last_status = "unavailable"
            source.last_message = msg
            _finish(db, job, JobStatus.FAILED, f"このソースは現在利用できません: {msg}", error=True)
            return

        require_ec = bool(config.get("require_ec_platform"))
        keep_non_ec = bool(config.get("keep_non_ec"))
        # job.max_candidates is "how many NEW sites to add". Sites saved by earlier searches are
        # skipped and not counted, so asking for 20 after 10 gives 20 different sites.
        target = job.max_candidates
        cap = int(config.get("max_candidates", 1000))
        limit = min(max(cap, target * NEW_TARGET_SCAN_FACTOR), MAX_SCAN) if target else cap
        tracker.message("ウェブサイトを取得しています。")

        seen_keys: set[str] = set()
        pending: list[tuple[Candidate, str]] = []

        def process_batch(batch: list[tuple[Candidate, str]], pool: ThreadPoolExecutor) -> None:
            results = list(pool.map(lambda cu: verify(fetcher, cu[0], cu[1]), batch))
            for v in results:
                _save(db, job, source, v, require_ec, keep_non_ec, seen_keys, enqueue_contacts)
            tracker.message(
                f"ウェブサイトを取得しています。（候補 {job.total_discovered} 件 / 新規 {job.total_new} 件 / 重複 {job.total_duplicates} 件）"
            )
            tracker.flush(force=True)

        with ThreadPoolExecutor(max_workers=settings.verify_workers) as pool:
            for cand in connector.discover():
                if tracker.should_stop() or job.total_discovered >= limit or (target and job.total_new >= target):
                    break
                job.total_discovered += 1
                url = normalize_url(cand.url)
                if not url or is_excluded_host(host_of(url)):
                    job.total_invalid += 1
                    continue
                key = url_key(url)
                if key in seen_keys:
                    job.total_duplicates += 1
                    continue
                seen_keys.add(key)
                if db.scalar(select(DiscoveredWebsite.id).where(DiscoveredWebsite.url_key == key)):
                    job.total_duplicates += 1
                    continue
                pending.append((cand, url))
                # never verify more at once than are still needed, so the target is not overshot
                if len(pending) >= (min(BATCH, target - job.total_new) if target else BATCH):
                    process_batch(pending, pool)
                    pending = []
            if pending and not tracker.should_stop() and not (target and job.total_new >= target):
                process_batch(pending, pool)

        source.state = state
        flag_modified(source, "state")
        source.last_checked_at = utcnow()
        outcomes = connector.outcomes
        failed = [o for o in outcomes if o.status == "failed"]
        skipped = [o for o in outcomes if o.status == "skipped"]
        ok = [o for o in outcomes if o.status == "ok"]
        summary = "; ".join(f"{o.method}:{o.status}{'（' + o.message + '）' if o.message else ''}" for o in outcomes)
        source.last_message = summary[:2000]

        if tracker.should_stop():
            source.last_status = "cancelled"
            _finish(db, job, JobStatus.CANCELLED, "検索を中止しました。")
            return
        if not ok and (failed or skipped) and job.total_discovered == 0:
            source.last_status = "unavailable"
            reason = " / ".join(o.message for o in failed + skipped if o.message)
            _finish(db, job, JobStatus.FAILED, f"このソースから取得できませんでした: {reason}", error=True)
            return
        source.last_status = "partial" if failed else "ok"
        if job.total_new == 0:
            msg = "検索が完了しました。該当するウェブサイトが見つかりませんでした。"
            if job.total_duplicates:
                msg = f"検索が完了しました。新しいウェブサイトはありませんでした（既存 {job.total_duplicates} 件）。"
        else:
            msg = f"検索が完了しました。新規ウェブサイトを {job.total_new} 件追加しました。"
        if target and job.total_new < target:
            msg += f" 指定の {target} 件に届きませんでした（現在このソースから取得できる新しいサイトはこれ以上ありません）。"
        if failed:
            msg += " 一部の取得方法でエラーが発生しました。"
        _finish(db, job, JobStatus.COMPLETED, msg)
    except Exception as exc:  # pragma: no cover - safety net
        log.exception("discovery job %s crashed", job_id)
        db.rollback()
        job = db.get(DiscoveryJob, job_id)
        if job:
            _finish(db, job, JobStatus.FAILED, f"予期しないエラーが発生しました: {exc.__class__.__name__}", error=True)
    finally:
        db.close()


def _save(
    db: Session,
    job: DiscoveryJob,
    source: DiscoverySource,
    v: Verified,
    require_ec: bool,
    keep_non_ec: bool,
    seen_keys: set[str],
    enqueue_contacts: Callable[[int], None] | None,
) -> None:
    cand, res, det = v.candidate, v.fetch, v.detection
    platform = resolve_platform(det.platform, cand.platform_hint, det.confidence)
    reachable = res.ok
    if cand.required_platform:
        if not reachable:
            job.total_failed += 1
            return
        if resolve_platform(det.platform, cand.required_platform) != cand.required_platform or not det.platform:
            job.total_filtered += 1
            return
    status = WebsiteStatus.ACTIVE
    if res.blocked_by_robots:
        status = WebsiteStatus.ROBOTS_BLOCKED
    elif not reachable:
        status = WebsiteStatus.UNREACHABLE
    if require_ec and not platform:
        if not reachable:
            job.total_failed += 1
            return
        if not keep_non_ec:
            job.total_filtered += 1
            return
        status = WebsiteStatus.NOT_EC

    key = url_key(v.url)
    if key != url_key(normalize_url(cand.url) or v.url):
        if key in seen_keys or db.scalar(select(DiscoveredWebsite.id).where(DiscoveredWebsite.url_key == key)):
            job.total_duplicates += 1
            return
        seen_keys.add(key)

    now = utcnow()
    values = dict(
        store_name=(cand.store_name or v.title or normalized_domain(v.url))[:500],
        website_url=v.url,
        url_key=key,
        normalized_domain=normalized_domain(v.url),
        detected_platform=platform,
        platform_evidence=", ".join(det.evidence[:5])[:500] if det.platform else (f"source:{cand.platform_hint}" if cand.platform_hint else None),
        discovery_source_id=source.id,
        discovery_job_id=job.id,
        discovery_date=now,
        last_checked_at=now,
        status=status,
        http_status=res.status_code,
        error_message=None if reachable else (res.error or "unreachable"),
        metadata_json={k: val for k, val in cand.metadata.items() if val is not None},
    )
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    stmt = (
        insert(DiscoveredWebsite)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["url_key"])
        .returning(DiscoveredWebsite.id)
    )
    new_id = db.execute(stmt).scalar_one_or_none()
    db.commit()
    if new_id is None:
        job.total_duplicates += 1
        return
    job.total_new += 1
    if enqueue_contacts and status in (WebsiteStatus.ACTIVE, WebsiteStatus.NOT_EC):
        try:
            enqueue_contacts(new_id)
        except Exception:  # pragma: no cover
            log.exception("failed to enqueue contact extraction for %s", new_id)


def _finish(db: Session, job: DiscoveryJob, status: str, message: str, error: bool = False) -> None:
    job.status = status
    job.completed_at = utcnow()
    job.message = message
    if error:
        job.error_message = message
    events = list(job.events or [])
    events.append({"t": utcnow().isoformat(), "level": "error" if error else "info", "msg": message})
    job.events = events[-MAX_EVENTS:]
    flag_modified(job, "events")
    db.commit()
