"""Common connector interface and registry.

A *connector* knows how to obtain store URLs from one discovery source. Connectors are
composed of one or more *methods* (strategies) that are actually permitted / available for
that source - e.g. an official showcase page, an official API, a public dataset or a CSV
export the user is entitled to. Which methods run, and their parameters, come from the
source's `config` JSON in the database, so administrators can tune or add sources without
code changes.
"""

from __future__ import annotations

import copy
from abc import ABC
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, ClassVar

from app.config import Settings
from app.http.fetcher import PoliteFetcher


@dataclass
class Candidate:
    url: str
    store_name: str | None = None
    platform_hint: str | None = None  # platform implied by the source itself (e.g. *.thebase.in)
    required_platform: str | None = None  # keep only if detection confirms this platform
    metadata: dict = field(default_factory=dict)


class ConnectorError(Exception):
    """A method failed (network error, unexpected format...)."""


class SourceUnavailable(ConnectorError):
    """The source cannot be used as configured (missing credentials, access denied, no listing)."""


@dataclass
class ConnectorContext:
    fetcher: PoliteFetcher
    settings: Settings
    config: dict
    source_id: int | None
    source_name: str
    source_url: str | None
    state: dict  # persisted between runs (cursors); mutate in place
    payload: dict  # job payload (e.g. CSV rows for manual imports)
    log: Callable[[str, str], None]  # (level, message)
    should_stop: Callable[[], bool]


@dataclass
class MethodOutcome:
    method: str
    status: str  # ok | skipped | failed
    message: str = ""
    yielded: int = 0


StrategyFn = Callable[["BaseConnector", dict], Iterator[Candidate]]

# method name -> (label, strategy function). Filled by app.connectors.strategies.
METHODS: dict[str, tuple[str, StrategyFn]] = {}


def method(name: str, label: str):
    def deco(fn: StrategyFn) -> StrategyFn:
        METHODS[name] = (label, fn)
        return fn

    return deco


def deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


class BaseConnector(ABC):
    """Base class. Subclasses declare which methods the source really supports."""

    key: ClassVar[str]
    label: ClassVar[str]
    category: ClassVar[str]
    platform: ClassVar[str | None] = None  # EC platform this source is about, if any
    supported_methods: ClassVar[tuple[str, ...]] = ()
    default_config: ClassVar[dict] = {}
    notes: ClassVar[str] = ""  # human readable limitations (Japanese)

    def __init__(self, ctx: ConnectorContext):
        self.ctx = ctx
        self.outcomes: list[MethodOutcome] = []
        # Config may define/override the platform (used by the generic connectors).
        self.platform = ctx.config.get("platform") or type(self).platform

    # -------------------------------------------------------------- helpers
    @classmethod
    def effective_config(cls, override: dict | None) -> dict:
        return deep_merge(cls.default_config, override or {})

    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {
            "key": cls.key,
            "label": cls.label,
            "category": cls.category,
            "platform": cls.platform,
            "supported_methods": [{"name": m, "label": METHODS[m][0]} for m in cls.supported_methods if m in METHODS],
            "default_config": cls.default_config,
            "notes": cls.notes,
        }

    def enabled_methods(self) -> list[str]:
        requested = self.ctx.config.get("methods") or list(self.supported_methods)
        return [m for m in requested if m in self.supported_methods and m in METHODS]

    def requirements(self) -> list[str]:
        """Return human-readable problems that prevent *every* method from running."""
        problems = []
        for m in self.enabled_methods():
            p = method_requirement(m, self.ctx.settings, self.ctx.config.get(m, {}), self.ctx.payload)
            if p is None:
                return []
            problems.append(p)
        if not self.enabled_methods():
            problems.append("利用可能な取得方法が設定されていません。")
        return problems

    # -------------------------------------------------------------- run
    def discover(self) -> Iterator[Candidate]:
        for name in self.enabled_methods():
            if self.ctx.should_stop():
                return
            label, fn = METHODS[name]
            params = self.ctx.config.get(name, {})
            missing = method_requirement(name, self.ctx.settings, params, self.ctx.payload)
            if missing:
                self.outcomes.append(MethodOutcome(name, "skipped", missing))
                self.ctx.log("warning", f"[{label}] スキップ: {missing}")
                continue
            outcome = MethodOutcome(name, "ok")
            self.outcomes.append(outcome)
            self.ctx.log("info", f"[{label}] 取得を開始します。")
            try:
                for cand in fn(self, params):
                    cand.metadata.setdefault("method", name)
                    outcome.yielded += 1
                    yield cand
                    if self.ctx.should_stop():
                        return
            except SourceUnavailable as exc:
                outcome.status, outcome.message = "failed", str(exc)
                self.ctx.log("error", f"[{label}] 利用できません: {exc}")
            except ConnectorError as exc:
                outcome.status, outcome.message = "failed", str(exc)
                self.ctx.log("error", f"[{label}] エラー: {exc}")
            else:
                self.ctx.log("info", f"[{label}] {outcome.yielded} 件の候補を取得しました。")


def method_requirement(name: str, settings: Settings, params: dict, payload: dict) -> str | None:
    """Return a message if a method cannot run (e.g. missing API key), else None."""
    if name == "search_api":
        if not (settings.brave_api_key or (settings.google_cse_api_key and settings.google_cse_cx)):
            return "検索APIキー（BRAVE_API_KEY または GOOGLE_CSE_API_KEY/GOOGLE_CSE_CX）が未設定です。"
        if not params.get("queries"):
            return "検索クエリが設定されていません。"
    if name == "rakuten_api" and not (settings.rakuten_application_id and settings.rakuten_access_key):
        return "楽天ウェブサービスの applicationId / accessKey（RAKUTEN_APPLICATION_ID / RAKUTEN_ACCESS_KEY）が未設定です。"
    if name == "yahoo_api" and not settings.yahoo_app_id:
        return "Yahoo!デベロッパーの Client ID（YAHOO_APP_ID）が未設定です。"
    if name == "gbizinfo_api" and not settings.gbizinfo_api_token:
        return "gBizINFO APIトークン（GBIZINFO_API_TOKEN）が未設定です。"
    if name == "csv_import" and not payload.get("rows"):
        return "CSVファイルがアップロードされていません（CSVインポートから実行してください）。"
    if name == "showcase" and params.get("render_js") and not settings.enable_playwright:
        return "このページはJavaScript描画が必要です（ENABLE_PLAYWRIGHT=true とブラウザのインストールが必要）。"
    if name in ("showcase",) and not params.get("pages"):
        return "取得対象ページ（pages）が設定されていません。"
    return None


# ------------------------------------------------------------------ registry
REGISTRY: dict[str, type[BaseConnector]] = {}


def register(cls: type[BaseConnector]) -> type[BaseConnector]:
    if cls.key in REGISTRY:
        raise ValueError(f"duplicate connector key {cls.key}")
    REGISTRY[cls.key] = cls
    return cls


def get_connector_class(key: str) -> type[BaseConnector] | None:
    return REGISTRY.get(key)
