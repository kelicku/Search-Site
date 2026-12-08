from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import ConnectionType, SourceCategory


class SourceBase(BaseModel):
    source_name: str = Field(min_length=1, max_length=200)
    source_category: str
    source_url: str | None = Field(default=None, max_length=1000)
    country: str = Field(default="JP", min_length=2, max_length=2)
    connection_type: str
    connector_key: str
    config: dict = Field(default_factory=dict)
    description: str | None = None
    enabled: bool = True
    sort_order: int = 0

    @field_validator("source_category")
    @classmethod
    def _cat(cls, v: str) -> str:
        if v not in SourceCategory.ALL:
            raise ValueError(f"source_category must be one of {SourceCategory.ALL}")
        return v

    @field_validator("connection_type")
    @classmethod
    def _ct(cls, v: str) -> str:
        if v not in ConnectionType.ALL:
            raise ValueError(f"connection_type must be one of {ConnectionType.ALL}")
        return v

    @field_validator("country")
    @classmethod
    def _country(cls, v: str) -> str:
        return v.upper()


class SourceCreate(SourceBase):
    pass


class SourceUpdate(BaseModel):
    source_name: str | None = Field(default=None, min_length=1, max_length=200)
    source_category: str | None = None
    source_url: str | None = None
    country: str | None = None
    connection_type: str | None = None
    connector_key: str | None = None
    config: dict | None = None
    description: str | None = None
    enabled: bool | None = None
    sort_order: int | None = None
    reset_state: bool = False


class SourceOut(SourceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    last_checked_at: datetime | None
    last_status: str | None
    last_message: str | None
    state: dict
    availability: list[str] = []  # problems preventing a run (e.g. missing API key)
    methods: list[str] = []
    connector_label: str | None = None
    platform: str | None = None
    description_display: str | None = None  # description in the requested display language


class WebsiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_name: str | None
    website_url: str
    normalized_domain: str
    detected_platform: str | None
    platform_evidence: str | None
    discovery_source_id: int | None
    discovery_source_name: str | None = None
    contact_page_url: str | None
    email_address: str | None
    email_source_url: str | None
    has_contact_form: bool
    contact_status: str
    discovery_date: datetime
    last_checked_at: datetime | None
    status: str
    http_status: int | None
    error_message: str | None


class WebsitePage(BaseModel):
    items: list[WebsiteOut]
    total: int
    page: int
    page_size: int


class JobCreate(BaseModel):
    source_id: int
    max_candidates: int | None = Field(default=None, ge=1, le=20000)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int | None
    source_name: str | None = None
    created_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    status: str
    total_discovered: int
    total_new: int
    total_duplicates: int
    total_invalid: int
    total_filtered: int
    total_failed: int
    message: str | None
    error_message: str | None
    events: list = []
    contacts_total: int = 0
    contacts_done: int = 0
