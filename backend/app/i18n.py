"""Display-language support (English / Japanese).

Messages, labels and notes are written in Japanese throughout the backend and stored that way
(job messages, logs, source descriptions). They are translated when the API sends them, based on
the language the browser asks for (header X-UI-Lang or ?lang=), so earlier results are translated
too. Platform and source names stay Japanese in the database (filters and admin edits use them);
only their display is translated (DISPLAY_NAMES, also sent to the frontend).

Japanese search data (contact-page keywords, CSV column aliases, fingerprints) is not interface
text and is never translated.
"""

from __future__ import annotations

import re

from fastapi import Request

LANGS = ("en", "ja")
DEFAULT_LANG = "en"


def request_lang(request: Request) -> str:
    lang = (request.headers.get("x-ui-lang") or request.query_params.get("lang") or DEFAULT_LANG).lower()[:2]
    return lang if lang in LANGS else DEFAULT_LANG


# ---------------------------------------------------------------------------------------------
# Platform, marketplace and source names (display only)
DISPLAY_NAMES: dict[str, str] = {
    "楽天市場": "Rakuten Ichiba",
    "Yahoo!ショッピング": "Yahoo! Shopping",
    "au PAY マーケット": "au PAY Market",
    "メルカリShops": "Mercari Shops",
    "カラーミーショップ": "Color Me Shop",
    "ショップサーブ": "Shopserve",
    "メルカート": "Mercart",
    "おちゃのこネット": "Ochanoko Net",
    "イージーマイショップ": "Easy My Shop",
    "らくうるカート": "Rakuuru Cart",
    "Bカート": "B-Cart",
    "リピスト": "Repist",
    "サブスクストア": "Subsc Store",
    "コマース21": "Commerce21",
    "e-shopsカートS": "e-shops Cart S",
    "アポツム": "Apotsumu",
    "gBizINFO（国内法人ディレクトリ）": "gBizINFO (Japanese company directory)",
    "gBizINFO（経済産業省 法人データベース）": "gBizINFO (METI corporate database)",
    "国内技術・ストアデータベース（Common Crawl）": "Japanese tech & store database (Common Crawl)",
    "技術・ストアデータベース（Common Crawl）": "Tech & store database (Common Crawl)",
    "汎用ディレクトリ（設定ベース）": "Generic directory (configurable)",
    "汎用ECプラットフォーム（設定ベース）": "Generic EC platform (configurable)",
}

# ---------------------------------------------------------------------------------------------
# Fixed texts: labels, notes, messages
TEXTS: dict[str, str] = {
    # categories / connection types
    "国内ECプラットフォーム": "Japanese EC platforms",
    "国内ECモール": "Japanese marketplaces",
    "ウェブサイト探索ディレクトリ": "Website discovery directories",
    "公式導入事例ページ": "Official case-study pages",
    "公式API": "Official API",
    "公開データセット": "Public dataset",
    "公開ディレクトリ（サイトマップ）": "Public directory (sitemap)",
    "検索API": "Search API",
    "CSVインポート": "CSV import",
    "複合": "Combined",
    # discovery methods
    "公式導入事例・ショーケースページ": "Official case studies / showcase pages",
    "Common Crawl 公開インデックス": "Common Crawl public index",
    "検索API（Brave / Google Programmable Search）": "Search API (Brave / Google Programmable Search)",
    "楽天ウェブサービス 商品検索API": "Rakuten Web Service item search API",
    "Yahoo!ショッピング 商品検索API (v3)": "Yahoo! Shopping item search API (v3)",
    "gBizINFO 法人情報API（経済産業省）": "gBizINFO corporate data API (METI)",
    "公開企業ディレクトリ（サイトマップ経由）": "Public company directory (via sitemap)",
    "企業ディレクトリ＋プラットフォーム判定": "Company directory + platform detection",
    "CSVインポート（契約データのエクスポート等）": "CSV import (e.g. exports from a subscribed service)",
    # connector notes (also seeded as source descriptions)
    "公式「導入事例」ページ（約140店舗）を取得。検索APIは任意。":
        "Collects the official case-study page (about 140 stores). The search API is optional.",
    "公式サイト（ec-cube.net）は自動アクセスに HTTP 403 を返すため使用しません。検索API・企業ディレクトリのサイト判定で取得します。":
        "The official site (ec-cube.net) returns HTTP 403 to automated access, so it is not used. Stores are found via the search API and company-directory platform detection.",
    "BASE は公開ストア一覧を提供していないため、Common Crawl 公開インデックスからショップのサブドメインを列挙します。":
        "BASE publishes no store list, so shop subdomains are listed from the Common Crawl public index.",
    "公開ストア一覧はないため Common Crawl の *.stores.jp を列挙します。":
        "There is no public store list, so *.stores.jp is listed from Common Crawl.",
    "公式事例ページにショップへの外部リンクがないため、Common Crawl の *.shop-pro.jp を列挙します。":
        "The official case-study page has no links to the shops, so *.shop-pro.jp is listed from Common Crawl.",
    "公式ショーケースは JavaScript 描画のため Playwright が必要です。":
        "The official showcase is rendered with JavaScript, so a browser (Playwright) is needed.",
    "公式「導入実績」ページからサイトURLを取得します。": "Collects site URLs from the official customer-list page.",
    "公式事例ページにはショップURLが掲載されていないため、検索API・ディレクトリ判定で取得します。":
        "The official case-study page lists no shop URLs, so stores are found via the search API and directory detection.",
    "w2solution.co.jp は自動アクセスに HTTP 403 を返すため、検索API・ディレクトリ判定で取得します。":
        "w2solution.co.jp returns HTTP 403 to automated access, so stores are found via the search API and directory detection.",
    "公式導入事例ページ（約100サイト）を取得します。": "Collects the official case-study page (about 100 sites).",
    "BtoB 専用カートのため多くのサイトはログインが必要です（ログイン後のページは取得しません）。":
        "A B2B-only cart: many sites require a login (pages behind a login are never collected).",
    "判定用フィンガープリントの精度は限定的です。必要に応じて検索クエリを調整してください。":
        "Platform detection for this cart is of limited accuracy. Adjust the search queries if needed.",
    "判定用フィンガープリントの精度は限定的です。": "Platform detection for this cart is of limited accuracy.",
    "楽天ウェブサービスの商品検索APIの結果から出店店舗（shopName / shopUrl）を抽出します。applicationId と accessKey が必要です。":
        "Extracts shops (shopName / shopUrl) from Rakuten Web Service item search results. Needs an applicationId and accessKey.",
    "Yahoo!ショッピング商品検索API(v3)の hits[].seller からストアを抽出します。Client ID が必要です。":
        "Extracts stores from hits[].seller of the Yahoo! Shopping item search API (v3). Needs a Client ID.",
    "公開された出店者APIはありません。検索API経由のみ対応します。":
        "There is no public seller API. Supported only through the search API.",
    "EC INSIGHT はログイン制の有料サービスで公開API・公開一覧がありません。契約アカウントからエクスポートしたCSVをインポートしてください。":
        "EC INSIGHT is a paid, login-only service with no public API or list. Import a CSV exported from your subscribed account.",
    "公開サイトマップから企業ページを巡回し、業種が小売・通販系の企業のホームページを取得します（robots.txt 準拠・低速）。ECプラットフォームが検出されたサイトのみ保存します。":
        "Visits company pages through the public sitemap and collects the websites of retail / mail-order companies (follows robots.txt, slow by design). Only sites with a detected EC platform are saved.",
    "経済産業省 gBizINFO の公式APIで法人のホームページURLを取得し、ECサイトのみ保存します。APIトークン（無料登録）が必要です。":
        "Gets company website URLs from METI's official gBizINFO API and saves only e-commerce sites. Needs an API token (free registration).",
    "Common Crawl の公開URLインデックスから、国内ホスティング型カートのショップを横断的に列挙します。":
        "Lists shops of Japanese hosted carts across platforms from the Common Crawl public URL index.",
    "管理画面から URL・CSSセレクタ等を設定して、任意の公開ディレクトリを追加できます。":
        "Add any public directory by configuring URLs, CSS selectors and so on in the admin screen.",
    "config.platform にプラットフォーム名を設定すると、新しい国内カートをコード変更なしで追加できます。":
        "Set config.platform to a platform name to add a new Japanese cart without code changes.",
    # requirement messages
    "利用可能な取得方法が設定されていません。": "No usable retrieval method is configured.",
    "検索APIキー（BRAVE_API_KEY または GOOGLE_CSE_API_KEY/GOOGLE_CSE_CX）が未設定です。":
        "No search API key is set (Brave Search API key, or Google CSE key + cx). Enter it on the Settings page.",
    "検索クエリが設定されていません。": "No search queries are configured.",
    "楽天ウェブサービスの applicationId / accessKey（RAKUTEN_APPLICATION_ID / RAKUTEN_ACCESS_KEY）が未設定です。":
        "The Rakuten applicationId / accessKey are not set. Enter them on the Settings page.",
    "Yahoo!デベロッパーの Client ID（YAHOO_APP_ID）が未設定です。":
        "The Yahoo! Developer Client ID is not set. Enter it on the Settings page.",
    "gBizINFO APIトークン（GBIZINFO_API_TOKEN）が未設定です。":
        "The gBizINFO API token is not set. Enter it on the Settings page.",
    "CSVファイルがアップロードされていません（CSVインポートから実行してください）。":
        "No CSV file was uploaded (run it as a CSV import).",
    "このページはJavaScript描画が必要です（ENABLE_PLAYWRIGHT=true とブラウザのインストールが必要）。":
        "This page needs JavaScript rendering (ENABLE_PLAYWRIGHT=true and a browser are required).",
    "取得対象ページ（pages）が設定されていません。": "No pages to collect are configured (pages).",
    # job messages
    "検索を開始しました。": "Search started.",
    "ウェブサイトを取得しています。": "Retrieving websites.",
    "検索が完了しました。": "Search complete.",
    "該当するウェブサイトが見つかりませんでした。": "No matching websites were found.",
    "一部の取得方法でエラーが発生しました。": "Some retrieval methods reported errors.",
    "検索を中止しました。": "Search cancelled.",
    "中止しています…": "Cancelling…",
    "アプリが終了したため中断されました。もう一度「検索開始」を押してください。":
        "Interrupted because the app was closed. Press \"Start search\" again.",
    "アプリが終了したため中断されました。": "Interrupted because the app was closed.",
    # API errors
    "ソースが見つかりません。": "Source not found.",
    "このソースは無効化されています。": "This source is disabled.",
    "このソースはCSVインポートに対応していません。": "This source does not support CSV import.",
    "ファイルサイズは5MBまでです。": "Files can be at most 5 MB.",
    "文字コードを判別できません（UTF-8 または Shift_JIS のCSVを使用してください）。":
        "Cannot detect the file encoding (use a UTF-8 or Shift_JIS CSV).",
    "CSVにデータ行がありません。1行目はヘッダー（例: website_url, store_name）にしてください。":
        "The CSV has no data rows. The first row must be a header (e.g. website_url, store_name).",
    "ジョブが見つかりません。": "Job not found.",
    "ウェブサイトが見つかりません。": "Website not found.",
    "同じ名前のソースが既に存在します。": "A source with this name already exists.",
    "source_category が不正です。": "Invalid source_category.",
    "connection_type が不正です。": "Invalid connection_type.",
    "実行中の検索があるため削除できません。": "Cannot delete: a search is running for this source.",
    "ADMIN_TOKEN が設定されていません。環境変数で設定してください。":
        "ADMIN_TOKEN is not set. Set it as an environment variable.",
    "管理者トークンが正しくありません。": "The admin token is incorrect.",
    # fetch / connector errors
    "robots.txt によりクロールが許可されていません。": "Crawling is not allowed by robots.txt.",
    "robots.txt によりアクセスが許可されていません。": "Access is not allowed by robots.txt.",
    "ページが見つかりません（HTTP 404）。ソース設定のURLを確認してください。":
        "Page not found (HTTP 404). Check the URL in the source settings.",
    "不明なエラー": "unknown error",
    "HTML以外の応答": "non-HTML response",
    "patterns（例: *.thebase.in）が設定されていません。": "No patterns are configured (e.g. *.thebase.in).",
    "keywords または genre_ids を設定してください。": "Set keywords or genre_ids.",
    "queries を設定してください。": "Set queries.",
    "names（法人名の検索キーワード）を設定してください。": "Set names (company-name search keywords).",
    "sitemap_index が設定されていません。": "sitemap_index is not set.",
    "サイトマップに子サイトマップがありません。": "The sitemap has no child sitemaps.",
    "ディレクトリを一巡しました。次回は先頭から再走査します。":
        "Finished a full pass of the directory. The next run starts from the beginning.",
    "プラットフォームが定義されていないコネクタでは使用できません。": "Not available for connectors without a platform.",
    # website / contact statuses (CSV)
    "稼働中": "Active",
    "接続不可": "Unreachable",
    "robots.txtで拒否": "Blocked by robots.txt",
    "EC未検出": "No EC platform",
    "連絡先取得待ち": "Contacts pending",
    "メール取得済み": "Email found",
    "フォームのみ": "Form only",
    "連絡先ページのみ": "Contact page only",
    "連絡先なし": "No contact info",
    "アクセス制限": "Access restricted",
    "取得エラー": "Error",
    "未判定": "Not detected",
    "あり": "Yes",
    # CSV headers
    "店舗名": "Store name",
    "ウェブサイトURL": "Website URL",
    "プラットフォーム": "Platform",
    "取得元": "Discovery source",
    "お問い合わせページ": "Contact page",
    "メールアドレス": "Email",
    "メール掲載ページ": "Email found on",
    "問い合わせフォーム": "Contact form",
    "取得日": "Discovery date",
    "ステータス": "Status",
    "連絡先ステータス": "Contact status",
    # settings page
    "楽天 アプリID (applicationId)": "Rakuten Application ID (applicationId)",
    "楽天 アクセスキー (accessKey)": "Rakuten Access Key (accessKey)",
    "楽天 Referer（Webアプリとして登録した場合のみ）": "Rakuten Referer (only if registered as a web application)",
    "Yahoo! Client ID (appid)": "Yahoo! Client ID (appid)",
    "gBizINFO APIトークン": "gBizINFO API token",
    "Brave Search APIキー": "Brave Search API key",
    "Google カスタム検索 APIキー": "Google Custom Search API key",
    "Google カスタム検索 検索エンジンID (cx)": "Google Custom Search engine ID (cx)",
    "クローラー名（User-Agent）": "Crawler name (User-Agent)",
    "検索API（どちらか一方）": "Search API (either one)",
    "クローラー": "Crawler",
    "楽天ウェブサービスでアプリを登録すると発行されます。": "Issued when you register an application with Rakuten Web Service.",
    "例: https://example.co.jp/": "e.g. https://example.co.jp/",
    "Yahoo!デベロッパーネットワークでアプリを登録すると発行されます。":
        "Issued when you register an application with the Yahoo! Developer Network.",
    "無料で申請できます。": "Free to apply for.",
    "サイト運営者が連絡・識別できるよう、会社名や連絡先URLを含めてください。":
        "Include your company name or a contact URL so site owners can identify and reach you.",
}

# Messages with numbers or names inside. Applied before the fixed fragments.
PATTERNS: list[tuple[re.Pattern, str]] = [(re.compile(p), r) for p, r in (
    (r"（候補 (\d+) 件 / 新規 (\d+) 件 / 重複 (\d+) 件）", r" (candidates \1 / new \2 / duplicates \3)"),
    (r"新規ウェブサイトを (\d+) 件追加しました。", r"Added \1 new websites."),
    (r"新しいウェブサイトはありませんでした（既存 (\d+) 件）。", r"No new websites (\1 already known)."),
    (r"指定の (\d+) 件に届きませんでした（現在このソースから取得できる新しいサイトはこれ以上ありません）。",
     r"Fewer than the \1 requested: this source has no more new sites right now."),
    (r"コネクタ「(.+?)」(?:は|が)登録されていません。", r'Connector "\1" is not registered.'),
    (r"このソースは既に検索中です（ジョブ #(\d+)）。", r"This source is already being searched (job #\1)."),
    (r"このソースは現在利用できません: ", "This source is not available right now: "),
    (r"このソースから取得できませんでした: ", "Could not retrieve anything from this source: "),
    (r"予期しないエラーが発生しました: ", "An unexpected error occurred: "),
    (r"バックグラウンド処理を開始できませんでした（Redis/ワーカーを確認してください）: ",
     "Could not start background processing (check Redis / the worker): "),
    (r"不明なコネクタです: ", "Unknown connector: "),
    (r"\] スキップ: ", "] Skipped: "),
    (r"\] 取得を開始します。", "] Starting."),
    (r"\] 利用できません: ", "] Not available: "),
    (r"\] エラー: ", "] Error: "),
    (r"\] (\d+) 件の候補を取得しました。", r"] Retrieved \1 candidates."),
    (r"アクセスが拒否されました（HTTP (\d+)）。自動取得は許可されていません。",
     r"Access denied (HTTP \1). Automated access is not allowed."),
    (r"^詳細ページ取得失敗 ", "Failed to fetch detail page "),
    (r"^取得失敗 ", "Failed to fetch "),
    (r"Common Crawl のインデックス一覧を取得できません（(.*)）。", r"Cannot get the Common Crawl index list (\1)."),
    (r"インデックスに接続できません（(.*)）。別のスナップショットを試します。",
     r"cannot connect to the index (\1). Trying another snapshot."),
    (r"インデックス (\d+)/(\d+) ページを読み込み中…", r"loading index page \1/\2…"),
    (r"Common Crawl インデックスが応答しません（混雑時は時間をおいて再実行してください）: ",
     "The Common Crawl index is not responding (it is often overloaded; try again later): "),
    (r"(Brave Search|Google Programmable Search) API 認証エラー（HTTP (\d+)）", r"\1 API authentication error (HTTP \2)"),
    (r"検索API エラー「(.*?)」: ", r'Search API error "\1": '),
    (r"楽天API エラー（HTTP (\d+)）: ", r"Rakuten API error (HTTP \1): "),
    (r"楽天API 取得失敗 ", "Rakuten API request failed "),
    (r"Yahoo!ショッピングAPI エラー（HTTP (\d+)）: ", r"Yahoo! Shopping API error (HTTP \1): "),
    (r"Yahoo API 取得失敗「(.*?)」", r'Yahoo API request failed "\1" '),
    (r"gBizINFO API 認証エラー（HTTP (\d+)）。トークンを確認してください。",
     r"gBizINFO API authentication error (HTTP \1). Check the token."),
    (r"gBizINFO 取得失敗 ", "gBizINFO request failed "),
    (r"サイトマップを取得できません ", "Cannot fetch the sitemap "),
    (r"サイトマップの解析に失敗しました: ", "Failed to parse the sitemap: "),
    (r"ディレクトリ (\d+) ページを走査し、条件に合う (\d+) 件を抽出しました（続きは次回実行時）。",
     r"Scanned \1 directory pages and extracted \2 matches (the next run continues from here)."),
)]

_FRAGMENTS = sorted({**DISPLAY_NAMES, **TEXTS}.items(), key=lambda kv: -len(kv[0]))
_PUNCT = (("（", " ("), ("）", ")"), ("「", '"'), ("」", '"'), ("、", ", "), ("：", ": "), ("・", " / "))


def tr(text: str | None, lang: str) -> str | None:
    """Translate interface text for display. Japanese (or unknown) text passes through."""
    if not text or lang != "en":
        return text
    if text in TEXTS:
        return TEXTS[text]
    if text in DISPLAY_NAMES:
        return DISPLAY_NAMES[text]
    out = text
    for rx, repl in PATTERNS:
        out = rx.sub(repl, out)
    for ja, en in _FRAGMENTS:
        if ja in out:
            out = out.replace(ja, en)
    for ja, en in _PUNCT:
        out = out.replace(ja, en)
    out = re.sub(r"([.!?:…)])(?=[A-Z\"])", r"\1 ", out)  # sentences that were joined without spaces
    return re.sub(r" {2,}", " ", out).strip()


def name(text: str | None, lang: str) -> str | None:
    """Display name of a platform / source."""
    if not text or lang != "en":
        return text
    return DISPLAY_NAMES.get(text, text)
