from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Infrastructure
    database_url: str = "postgresql+psycopg://jpdisc:jpdisc@localhost:5432/jpdisc"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:3000"

    # Token required for source administration endpoints (X-Admin-Token header).
    admin_token: str = "change-me"

    # Crawler behaviour
    crawler_user_agent: str = "JPStoreDiscoveryBot/1.0"
    request_timeout: float = 15.0
    per_host_delay: float = 2.0  # minimum seconds between requests to the same host
    max_retries: int = 3
    max_response_bytes: int = 4_000_000
    verify_workers: int = 8
    contact_max_pages: int = 6
    robots_cache_ttl: int = 3600
    enable_playwright: bool = False

    # Discovery source credentials (all optional; connectors report when missing)
    rakuten_application_id: str = ""
    rakuten_access_key: str = ""
    rakuten_referer: str = ""
    yahoo_app_id: str = ""
    gbizinfo_api_token: str = ""
    brave_api_key: str = ""
    google_cse_api_key: str = ""
    google_cse_cx: str = ""

    # Run Celery tasks inline (tests / development without a worker)
    celery_eager: bool = False

    # Desktop (single-file Windows build): SQLite + in-process threads instead of
    # PostgreSQL + Celery/Redis, the static frontend served by FastAPI, and the system browser.
    desktop_mode: bool = False
    frontend_dir: str = ""  # directory with the exported Next.js site (desktop build)
    browser_channel: str = ""  # Playwright channel, e.g. "msedge" (preinstalled on Windows) or "chrome"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
