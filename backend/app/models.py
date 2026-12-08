"""Relational schema.

Three concepts are kept strictly separate:
* DiscoverySource   - where store URLs are obtained (showcase page, API, directory ...)
* detected_platform - the e-commerce technology a store runs on (column on DiscoveredWebsite)
* DiscoveredWebsite - the actual business website
"""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# JSONB on PostgreSQL, JSON (text) on SQLite.
JSONType = JSON().with_variant(JSONB, "postgresql")


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on every backend (SQLite stores no timezone)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
            if dialect.name == "sqlite":
                value = value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class SourceCategory:
    EC_PLATFORM = "ec_platform"
    MARKETPLACE = "marketplace"
    DIRECTORY = "directory"
    ALL = (EC_PLATFORM, MARKETPLACE, DIRECTORY)


class ConnectionType:
    SHOWCASE_CRAWL = "showcase_crawl"  # official showcase / case-study pages
    OFFICIAL_API = "official_api"  # vendor-provided API with credentials
    PUBLIC_DATASET = "public_dataset"  # e.g. Common Crawl index
    SITEMAP_DIRECTORY = "sitemap_directory"  # public directory crawled through its sitemap
    SEARCH_API = "search_api"  # permitted web search API (Brave / Google CSE)
    MANUAL_IMPORT = "manual_import"  # CSV exported by the user from a service they subscribe to
    COMPOSITE = "composite"  # several of the above
    ALL = (
        SHOWCASE_CRAWL,
        OFFICIAL_API,
        PUBLIC_DATASET,
        SITEMAP_DIRECTORY,
        SEARCH_API,
        MANUAL_IMPORT,
        COMPOSITE,
    )


class WebsiteStatus:
    ACTIVE = "active"  # reachable, verified
    UNREACHABLE = "unreachable"  # timeout / HTTP error during verification
    ROBOTS_BLOCKED = "robots_blocked"  # robots.txt disallows our crawler
    NOT_EC = "not_ec"  # reachable but no EC platform detected (directory sources)


class ContactStatus:
    PENDING = "pending"
    EMAIL_FOUND = "email_found"
    FORM_ONLY = "form_only"
    PAGE_ONLY = "page_only"
    NOT_FOUND = "not_found"
    BLOCKED = "blocked"
    ERROR = "error"


class JobStatus:
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    ACTIVE = (QUEUED, RUNNING, CANCELLING)


class DiscoverySource(Base):
    __tablename__ = "discovery_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    source_category: Mapped[str] = mapped_column(String(40), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    country: Mapped[str] = mapped_column(String(2), default="JP", nullable=False)
    connection_type: Mapped[str] = mapped_column(String(40), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    # Extension columns
    connector_key: Mapped[str] = mapped_column(String(80), nullable=False)
    config: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    state: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)  # resumable cursors
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_status: Mapped[str | None] = mapped_column(String(40))
    last_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)

    jobs: Mapped[list["DiscoveryJob"]] = relationship(back_populates="source")


class DiscoveredWebsite(Base):
    __tablename__ = "discovered_websites"
    __table_args__ = (
        # url_key = host without "www." + path without trailing slash, scheme-independent.
        UniqueConstraint("url_key", name="uq_discovered_websites_url_key"),
        Index("ix_discovered_websites_discovery_date", "discovery_date"),
        Index("ix_discovered_websites_platform", "detected_platform"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_name: Mapped[str | None] = mapped_column(String(500))
    website_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    normalized_domain: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    detected_platform: Mapped[str | None] = mapped_column(String(100))
    discovery_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("discovery_sources.id", ondelete="SET NULL"), index=True
    )
    contact_page_url: Mapped[str | None] = mapped_column(String(1000))
    email_address: Mapped[str | None] = mapped_column(String(320))
    discovery_date: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(40), nullable=False)

    # Extension columns
    url_key: Mapped[str] = mapped_column(String(1000), nullable=False)
    platform_evidence: Mapped[str | None] = mapped_column(String(500))
    http_status: Mapped[int | None] = mapped_column(Integer)
    has_contact_form: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contact_status: Mapped[str] = mapped_column(String(40), default=ContactStatus.PENDING, nullable=False)
    contact_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    email_source_url: Mapped[str | None] = mapped_column(String(1000))
    discovery_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("discovery_jobs.id", ondelete="SET NULL"), index=True
    )
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)

    source: Mapped[DiscoverySource | None] = relationship()


class DiscoveryJob(Base):
    __tablename__ = "discovery_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("discovery_sources.id", ondelete="SET NULL"), index=True)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.QUEUED, nullable=False)
    total_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_new: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_duplicates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)

    # Extension columns
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    total_invalid: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_filtered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_candidates: Mapped[int | None] = mapped_column(Integer)
    message: Mapped[str | None] = mapped_column(Text)
    events: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)  # e.g. imported CSV rows
    celery_task_id: Mapped[str | None] = mapped_column(String(100))

    source: Mapped[DiscoverySource | None] = relationship(back_populates="jobs")


class AppSetting(Base):
    """Settings edited in the UI (API keys etc.). They override the environment values."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)
