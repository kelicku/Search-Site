"""Every piece of interface text must have an English version (display language "en")."""

import re

import pytest

from app import connectors  # noqa: F401  (registers connectors)
from app.api.sources import CATEGORY_LABELS, CONNECTION_TYPE_LABELS
from app.api.websites import CONTACT_LABELS, STATUS_LABELS
from app.config import Settings
from app.connectors import METHODS, REGISTRY
from app.connectors.base import method_requirement
from app.i18n import name, tr
from app.platforms.detector import ALL_PLATFORM_NAMES
from app.seed import CATALOG
from app.services.app_settings import EDITABLE

JP = re.compile(r"[぀-ヿ㐀-鿿！-｠]")


def fixed_texts():
    yield from CATEGORY_LABELS.values()
    yield from CONNECTION_TYPE_LABELS.values()
    yield from STATUS_LABELS.values()
    yield from CONTACT_LABELS.values()
    yield from (label for label, *_ in METHODS.values())
    for c in REGISTRY.values():
        yield c.label
        if c.notes:
            yield c.notes
    blank = Settings(enable_playwright=False, brave_api_key="", google_cse_api_key="", rakuten_application_id="",
                     rakuten_access_key="", yahoo_app_id="", gbizinfo_api_token="")
    for m in METHODS:
        for cfg in ({}, {"render_js": True}):
            msg = method_requirement(m, blank, cfg, {})
            if msg:
                yield msg
    for s in EDITABLE:
        yield from (x for x in (s.label, s.group, s.help) if x)


@pytest.mark.parametrize("text", sorted(set(fixed_texts())))
def test_fixed_text_has_english(text):
    assert not JP.search(tr(text, "en")), tr(text, "en")


@pytest.mark.parametrize("text", sorted({row[0] for row in CATALOG} | set(ALL_PLATFORM_NAMES)))
def test_names_have_english(text):
    assert not JP.search(name(text, "en")), text


DYNAMIC = [
    "ウェブサイトを取得しています。（候補 12 件 / 新規 5 件 / 重複 7 件）",
    "検索が完了しました。新規ウェブサイトを 5 件追加しました。 一部の取得方法でエラーが発生しました。",
    "検索が完了しました。新しいウェブサイトはありませんでした（既存 3 件）。",
    "検索が完了しました。新規ウェブサイトを 4 件追加しました。 指定の 20 件に届きませんでした（現在このソースから取得できる新しいサイトはこれ以上ありません）。",
    "検索が完了しました。該当するウェブサイトが見つかりませんでした。",
    "このソースは現在利用できません: 検索APIキー（BRAVE_API_KEY または GOOGLE_CSE_API_KEY/GOOGLE_CSE_CX）が未設定です。 / CSVファイルがアップロードされていません（CSVインポートから実行してください）。",
    "このソースから取得できませんでした: アクセスが拒否されました（HTTP 403）。自動取得は許可されていません。",
    "[公式導入事例・ショーケースページ] 取得を開始します。",
    "[公式導入事例・ショーケースページ] 140 件の候補を取得しました。",
    "[検索API（Brave / Google Programmable Search）] スキップ: 検索APIキー（BRAVE_API_KEY または GOOGLE_CSE_API_KEY/GOOGLE_CSE_CX）が未設定です。",
    "[Common Crawl 公開インデックス] エラー: Common Crawl インデックスが応答しません（混雑時は時間をおいて再実行してください）: x",
    "取得失敗 https://example.jp/: ページが見つかりません（HTTP 404）。ソース設定のURLを確認してください。",
    "CC-MAIN-2026 *.thebase.in: インデックスに接続できません（http_504）。別のスナップショットを試します。",
    "*.thebase.in: CC-MAIN-2026 インデックス 2/10 ページを読み込み中…",
    "ディレクトリ 120 ページを走査し、条件に合う 8 件を抽出しました（続きは次回実行時）。",
    "コネクタ「foo」が登録されていません。",
    "このソースは既に検索中です（ジョブ #12）。",
    "予期しないエラーが発生しました: ValueError",
    "showcase:ok; search_api:skipped（検索APIキー（BRAVE_API_KEY または GOOGLE_CSE_API_KEY/GOOGLE_CSE_CX）が未設定です。）",
    "Brave Search API 認証エラー（HTTP 401）",
    "楽天API エラー（HTTP 400）: wrong_parameter",
    "Yahoo API 取得失敗「shoes」start=1: robots.txt によりクロールが許可されていません。",
    "gBizINFO API 認証エラー（HTTP 401）。トークンを確認してください。",
    "アプリが終了したため中断されました。もう一度「検索開始」を押してください。",
]


@pytest.mark.parametrize("text", DYNAMIC)
def test_dynamic_messages_have_english(text):
    out = tr(text, "en")
    assert not JP.search(out), out
    assert "  " not in out


def test_examples_read_naturally():
    assert tr("検索が完了しました。新規ウェブサイトを 5 件追加しました。", "en") == "Search complete. Added 5 new websites."
    assert tr("ウェブサイトを取得しています。（候補 12 件 / 新規 5 件 / 重複 7 件）", "en") == \
        "Retrieving websites. (candidates 12 / new 5 / duplicates 7)"
    assert tr("[公式導入事例・ショーケースページ] 140 件の候補を取得しました。", "en") == \
        "[Official case studies / showcase pages] Retrieved 140 candidates."


def test_user_data_stays_and_spacing():
    # A Japanese search keyword is user data and is kept as is.
    assert tr("Yahoo API 取得失敗「靴」start=1: x", "en") == 'Yahoo API request failed "靴" start=1: x'


def test_japanese_passes_through():
    text = "検索が完了しました。新規ウェブサイトを 5 件追加しました。"
    assert tr(text, "ja") == text
    assert name("楽天市場", "ja") == "楽天市場"
