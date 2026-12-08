"""The requested number counts only NEW sites, and the copy lists return what was found.

Runs the real discovery job against a temporary SQLite database with a fake connector
(no network): the connector always starts from the beginning, the worst case for duplicates.
"""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.connectors.base import Candidate
from app.db import Base
from app.http.fetcher import FetchResult
from app.models import DiscoveredWebsite, DiscoveryJob, DiscoverySource, JobStatus
from app.platforms.detector import Detection
from app.services import discovery

ALL = [f"https://shop{i:03d}.teststore-jp.com/" for i in range(60)]


class FakeConnector:
    key = "fake"
    available = ALL

    def __init__(self, ctx):
        self.ctx = ctx
        self.outcomes = []

    @classmethod
    def effective_config(cls, override):
        return dict(override or {})

    def requirements(self):
        return []

    def discover(self):
        from app.connectors.base import MethodOutcome

        for u in self.available:
            yield Candidate(url=u, store_name=u.split("//")[1].split(".")[0])
        self.outcomes.append(MethodOutcome("fake", "ok"))


def fake_verify(fetcher, cand, url):
    res = FetchResult(url=url, final_url=url, status_code=200, text="<html><title>t</title></html>", content_type="text/html")
    return discovery.Verified(cand, url, res, Detection("MakeShop", 1.0, ["test"]), "t")


@pytest.fixture()
def db_factory(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 't.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(discovery, "SessionLocal", Session)
    monkeypatch.setattr(discovery, "get_connector_class", lambda key: FakeConnector)
    monkeypatch.setattr(discovery, "verify", fake_verify)
    FakeConnector.available = ALL
    with Session() as db:
        db.add(DiscoverySource(source_name="Fake", source_category="ec_platform", connection_type="official_api",
                               connector_key="fake", config={}, state={}))
        db.commit()
    return Session


def run(Session, n):
    with Session() as db:
        src = db.scalar(select(DiscoverySource))
        job = DiscoveryJob(source_id=src.id, status=JobStatus.QUEUED, max_candidates=n, payload={})
        db.add(job)
        db.commit()
        jid = job.id
    discovery.run_discovery_job(jid)
    with Session() as db:
        job = db.get(DiscoveryJob, jid)
        urls = set(db.scalars(select(DiscoveredWebsite.website_url).where(DiscoveredWebsite.discovery_job_id == jid)))
        return job, urls


def test_second_search_gets_requested_number_of_different_sites(db_factory):
    job1, first = run(db_factory, 10)
    assert job1.status == JobStatus.COMPLETED
    assert job1.total_new == 10 and len(first) == 10

    job2, second = run(db_factory, 20)
    assert job2.total_new == 20 and len(second) == 20
    assert not (first & second), "a site from the first search came back in the second"
    assert job2.total_duplicates == 10  # the first 10 were seen and skipped, not counted

    with db_factory() as db:
        assert len(db.scalars(select(DiscoveredWebsite)).all()) == 30


def test_shortfall_is_reported_when_source_runs_out(db_factory):
    FakeConnector.available = ALL[:15]
    run(db_factory, 10)
    job, urls = run(db_factory, 20)
    assert job.total_new == 5 and len(urls) == 5
    assert "指定の 20 件に届きませんでした" in job.message


def test_copy_list_urls_and_emails(db_factory):
    job, urls = run(db_factory, 5)
    with db_factory() as db:
        sites = db.scalars(select(DiscoveredWebsite).order_by(DiscoveredWebsite.id)).all()
        sites[0].email_address = "info@shop000.teststore-jp.com"
        sites[1].email_address = "INFO@shop000.teststore-jp.com"  # same address, different case
        sites[2].email_address = "sales@shop002.teststore-jp.com"
        db.commit()

    from app.api.jobs import list_jobs
    from app.api.websites import Filters, copy_list

    def flt(**kw):
        base = dict(q=None, platform=None, source_id=None, has_email=None, has_contact=None, status=None,
                    contact_status=None, job_id=None, sort="discovery_date_desc")
        return Filters(**{**base, **kw})

    with db_factory() as db:
        r = copy_list(field="url", f=flt(job_id=job.id), db=db)
        assert r["count"] == 5 and set(r["items"]) == urls
        r = copy_list(field="email", f=flt(), db=db)
        assert r["count"] == 2
        assert {e.lower() for e in r["items"]} == {"info@shop000.teststore-jp.com", "sales@shop002.teststore-jp.com"}
        r = copy_list(field="email", f=flt(has_email=False), db=db)
        assert r["count"] == 0
        jobs = list_jobs(source_id=None, limit=1, offset=0, db=db, lang="en")
        assert len(jobs) == 1 and jobs[0].id == job.id
        assert list_jobs(source_id=None, limit=1, offset=1, db=db, lang="en") == []
