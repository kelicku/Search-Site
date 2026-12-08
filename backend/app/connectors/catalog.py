"""Source-specific connectors.

Each class states which discovery methods are genuinely available for that source and
ships sensible defaults. Defaults were chosen from what each source publicly offers:

* Official showcase pages with outbound store links (verified to be crawlable):
  MakeShop, ebisumart, メルカート, イージーマイショップ. futureshop's showcase is rendered by
  JavaScript and needs Playwright.
* ec-cube.net answers automated requests with HTTP 403, so EC-CUBE discovery relies on a
  search API and on fingerprinting company websites from a public directory instead.
* Hosted platforms whose stores live on platform subdomains (BASE, STORES, カラーミー,
  おちゃのこ, イージーマイショップ, らくうる, Bカート) can be enumerated from Common Crawl.
* Marketplaces: 楽天/Yahoo! have official APIs (credentials required). au PAY マーケット and
  メルカリShops publish no seller API, so only a search API is offered.
* EC INSIGHT is a login-only paid service: CSV import of the user's own export only.

All values below can be overridden per source from the admin screen (config JSON).
"""

from app.connectors.base import BaseConnector, register
from app.models import SourceCategory

EC_INDUSTRY_KEYWORDS = ["小売", "通信販売", "通販", "ネットショップ", "オンラインショップ", "EC", "卸売"]

APOTSUMU_FINGERPRINT = {
    "sitemap_index": "https://apotsumu.com/sitemap-company.xml",
    "skip_sitemap_pattern": "news",
    "page_url_pattern": r"/company/\d+",
    "industry_keywords": EC_INDUSTRY_KEYWORDS,
    "name_keywords": ["通販", "ショップ", "ストア", "オンライン", "商店", "本舗", "商会"],
    "max_pages_per_run": 150,
}


class PlatformConnector(BaseConnector):
    category = SourceCategory.EC_PLATFORM


class MarketplaceConnector(BaseConnector):
    category = SourceCategory.MARKETPLACE


class DirectoryConnector(BaseConnector):
    category = SourceCategory.DIRECTORY


def _hosted(patterns: list[str], queries: list[str], extra_methods: tuple[str, ...] = ()) -> dict:
    return {
        "methods": ["commoncrawl", "search_api", *extra_methods],
        "commoncrawl": {"patterns": patterns, "max_hosts": 300, "pages_per_run": 1},
        "search_api": {"queries": queries, "max_results_per_query": 50, "require_platform": True},
    }


def _selfhosted(queries: list[str]) -> dict:
    return {
        "methods": ["search_api", "directory_fingerprint"],
        "search_api": {"queries": queries, "max_results_per_query": 50, "require_platform": True},
        "directory_fingerprint": APOTSUMU_FINGERPRINT,
    }


SELF_HOSTED_METHODS = ("search_api", "directory_fingerprint", "showcase", "csv_import")
HOSTED_METHODS = ("commoncrawl", "search_api", "showcase", "csv_import")


# ============================================================ Japanese EC platforms
@register
class MakeShopConnector(PlatformConnector):
    key = "makeshop"
    label = "MakeShop"
    platform = "MakeShop"
    supported_methods = ("showcase", "search_api", "directory_fingerprint", "csv_import")
    default_config = {
        "methods": ["showcase", "search_api"],
        "showcase": {
            "pages": ["https://www.makeshop.jp/main/case_study/"],
            "link_selector": "li.contents-list a[href]",
        },
        "search_api": {"queries": ['"shopdetail" "makeshop"', "MakeShop 公式オンラインショップ"], "require_platform": True},
        "directory_fingerprint": APOTSUMU_FINGERPRINT,
    }
    notes = "公式「導入事例」ページ（約140店舗）を取得。検索APIは任意。"


@register
class ECCubeConnector(PlatformConnector):
    key = "eccube"
    label = "EC-CUBE"
    platform = "EC-CUBE"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"EC-CUBE" オンラインショップ 特定商取引法', 'inurl:"products/list" EC-CUBE'])
    notes = "公式サイト（ec-cube.net）は自動アクセスに HTTP 403 を返すため使用しません。検索API・企業ディレクトリのサイト判定で取得します。"


@register
class BASEConnector(PlatformConnector):
    key = "base"
    label = "BASE"
    platform = "BASE"
    supported_methods = HOSTED_METHODS
    default_config = _hosted(["*.thebase.in", "*.base.shop", "*.base.ec", "*.theshop.jp", "*.buyshop.jp", "*.official.ec"],
                             ["site:thebase.in", "site:base.shop"])
    notes = "BASE は公開ストア一覧を提供していないため、Common Crawl 公開インデックスからショップのサブドメインを列挙します。"


@register
class STORESConnector(PlatformConnector):
    key = "stores"
    label = "STORES"
    platform = "STORES"
    supported_methods = HOSTED_METHODS
    default_config = _hosted(["*.stores.jp"], ["site:stores.jp"])
    notes = "公開ストア一覧はないため Common Crawl の *.stores.jp を列挙します。"


@register
class ColorMeConnector(PlatformConnector):
    key = "colorme"
    label = "カラーミーショップ"
    platform = "カラーミーショップ"
    supported_methods = HOSTED_METHODS
    default_config = _hosted(["*.shop-pro.jp"], ["site:shop-pro.jp"])
    notes = "公式事例ページにショップへの外部リンクがないため、Common Crawl の *.shop-pro.jp を列挙します。"


@register
class FutureShopConnector(PlatformConnector):
    key = "futureshop"
    label = "futureshop"
    platform = "futureshop"
    supported_methods = SELF_HOSTED_METHODS
    default_config = {
        **_selfhosted(['"futureshop" オンラインショップ']),
        "methods": ["showcase", "search_api", "directory_fingerprint"],
        "showcase": {"pages": ["https://www.future-shop.jp/showcase/"], "render_js": True},
    }
    notes = "公式ショーケースは JavaScript 描画のため Playwright が必要です。"


@register
class ShopServeConnector(PlatformConnector):
    key = "shopserve"
    label = "ショップサーブ"
    platform = "ショップサーブ"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"ショップサーブ" 通販サイト'])


@register
class EbisumartConnector(PlatformConnector):
    key = "ebisumart"
    label = "ebisumart"
    platform = "ebisumart"
    supported_methods = SELF_HOSTED_METHODS
    default_config = {
        **_selfhosted(['"ebisumart" 通販']),
        "methods": ["showcase", "search_api"],
        "showcase": {"pages": ["https://ebisumart.com/example.html"]},
    }
    notes = "公式「導入実績」ページからサイトURLを取得します。"


@register
class EcbeingConnector(PlatformConnector):
    key = "ecbeing"
    label = "ecbeing"
    platform = "ecbeing"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"ecbeing" 公式通販サイト'])
    notes = "公式事例ページにはショップURLが掲載されていないため、検索API・ディレクトリ判定で取得します。"


@register
class EcforceConnector(PlatformConnector):
    key = "ecforce"
    label = "ecforce"
    platform = "ecforce"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"ecforce" 公式通販'])


@register
class W2Connector(PlatformConnector):
    key = "w2"
    label = "W2"
    platform = "W2"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['inurl:"Form/Product/ProductList.aspx"'])
    notes = "w2solution.co.jp は自動アクセスに HTTP 403 を返すため、検索API・ディレクトリ判定で取得します。"


@register
class MercartConnector(PlatformConnector):
    key = "mercart"
    label = "メルカート"
    platform = "メルカート"
    supported_methods = SELF_HOSTED_METHODS
    default_config = {
        **_selfhosted(['"メルカート" 通販サイト']),
        "methods": ["showcase", "search_api"],
        "showcase": {"pages": ["https://mercart.jp/case/"]},
    }
    notes = "公式導入事例ページ（約100サイト）を取得します。"


@register
class OchanokoConnector(PlatformConnector):
    key = "ochanoko"
    label = "おちゃのこネット"
    platform = "おちゃのこネット"
    supported_methods = HOSTED_METHODS
    default_config = _hosted(["*.ocnk.net", "*.ocnk.me"], ["site:ocnk.net"])


@register
class EasyMyShopConnector(PlatformConnector):
    key = "easymyshop"
    label = "イージーマイショップ"
    platform = "イージーマイショップ"
    supported_methods = HOSTED_METHODS
    default_config = {
        **_hosted(["*.easy-myshop.jp"], ["site:easy-myshop.jp"]),
        "methods": ["showcase", "commoncrawl", "search_api"],
        "showcase": {"pages": ["https://www.easy-myshop.jp/example.html"]},
    }


@register
class RakuuruConnector(PlatformConnector):
    key = "rakuuru"
    label = "らくうるカート"
    platform = "らくうるカート"
    supported_methods = HOSTED_METHODS
    default_config = _hosted(["*.raku-uru.jp"], ["site:raku-uru.jp"])


@register
class WelcartConnector(PlatformConnector):
    key = "welcart"
    label = "Welcart"
    platform = "Welcart"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"Welcart" オンラインショップ'])


@register
class BCartConnector(PlatformConnector):
    key = "bcart"
    label = "Bカート"
    platform = "Bカート"
    supported_methods = HOSTED_METHODS
    default_config = _hosted(["*.bcart.jp"], ["site:bcart.jp"])
    notes = "BtoB 専用カートのため多くのサイトはログインが必要です（ログイン後のページは取得しません）。"


@register
class AishipConnector(PlatformConnector):
    key = "aiship"
    label = "aiship"
    platform = "aiship"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"aiship" 通販'])


@register
class RepistConnector(PlatformConnector):
    key = "repist"
    label = "リピスト"
    platform = "リピスト"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"リピスト" 定期通販'])
    notes = "判定用フィンガープリントの精度は限定的です。必要に応じて検索クエリを調整してください。"


@register
class SubscStoreConnector(PlatformConnector):
    key = "subscstore"
    label = "サブスクストア"
    platform = "サブスクストア"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"サブスクストア" 定期便'])
    notes = "判定用フィンガープリントの精度は限定的です。"


@register
class Commerce21Connector(PlatformConnector):
    key = "commerce21"
    label = "コマース21"
    platform = "コマース21"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"コマース21" Sell-Side Solution 通販'])
    notes = "判定用フィンガープリントの精度は限定的です。"


@register
class SIWebShoppingConnector(PlatformConnector):
    key = "siwebshopping"
    label = "SI Web Shopping"
    platform = "SI Web Shopping"
    supported_methods = SELF_HOSTED_METHODS
    default_config = _selfhosted(['"SI Web Shopping"'])


@register
class EShopsCartSConnector(PlatformConnector):
    key = "eshopscarts"
    label = "e-shopsカートS"
    platform = "e-shopsカートS"
    supported_methods = HOSTED_METHODS
    default_config = {
        "methods": ["search_api"],
        "search_api": {"queries": ["site:e-shops.jp カートS"], "require_platform": True},
        "commoncrawl": {"patterns": ["*.e-shops.jp"]},
    }


# ============================================================ marketplaces
@register
class RakutenConnector(MarketplaceConnector):
    key = "rakuten"
    label = "楽天市場"
    platform = "楽天市場"
    supported_methods = ("rakuten_api", "search_api", "csv_import")
    default_config = {
        "methods": ["rakuten_api"],
        "rakuten_api": {
            "endpoint": "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20220601",
            "keywords": ["送料無料", "ギフト", "国産"],
            "max_pages": 10,
            "access_key_location": "header",
        },
        "search_api": {"queries": ["site:www.rakuten.co.jp"], "url_mode": "first_path_segment", "require_platform": False},
    }
    notes = "楽天ウェブサービスの商品検索APIの結果から出店店舗（shopName / shopUrl）を抽出します。applicationId と accessKey が必要です。"


@register
class YahooShoppingConnector(MarketplaceConnector):
    key = "yahoo_shopping"
    label = "Yahoo!ショッピング"
    platform = "Yahoo!ショッピング"
    supported_methods = ("yahoo_api", "search_api", "csv_import")
    default_config = {
        "methods": ["yahoo_api"],
        "yahoo_api": {"queries": ["送料無料", "ギフト", "国産"], "results": 50, "max_items_per_query": 500},
        "search_api": {"queries": ["site:store.shopping.yahoo.co.jp"], "url_mode": "first_path_segment", "require_platform": False},
    }
    notes = "Yahoo!ショッピング商品検索API(v3)の hits[].seller からストアを抽出します。Client ID が必要です。"


@register
class AuPayMarketConnector(MarketplaceConnector):
    key = "aupay_market"
    label = "au PAY マーケット"
    platform = "au PAY マーケット"
    supported_methods = ("search_api", "csv_import")
    default_config = {
        "methods": ["search_api"],
        "search_api": {"queries": ["site:wowma.jp/user"], "url_mode": "as_is", "require_platform": False},
    }
    notes = "公開された出店者APIはありません。検索API経由のみ対応します。"


@register
class MercariShopsConnector(MarketplaceConnector):
    key = "mercari_shops"
    label = "メルカリShops"
    platform = "メルカリShops"
    supported_methods = ("search_api", "csv_import")
    default_config = {
        "methods": ["search_api"],
        "search_api": {"queries": ["site:mercari-shops.com/shops"], "url_mode": "as_is", "require_platform": False},
    }
    notes = "公開された出店者APIはありません。検索API経由のみ対応します。"


# ============================================================ directories / databases
@register
class ECInsightConnector(DirectoryConnector):
    key = "ecinsight"
    label = "EC INSIGHT"
    supported_methods = ("csv_import",)
    default_config = {"methods": ["csv_import"], "csv_import": {}, "require_ec_platform": False}
    notes = "EC INSIGHT はログイン制の有料サービスで公開API・公開一覧がありません。契約アカウントからエクスポートしたCSVをインポートしてください。"


@register
class ApotsumuConnector(DirectoryConnector):
    key = "apotsumu"
    label = "アポツム"
    supported_methods = ("sitemap_directory", "csv_import")
    default_config = {
        "methods": ["sitemap_directory"],
        "sitemap_directory": {**APOTSUMU_FINGERPRINT, "max_pages_per_run": 200},
        "require_ec_platform": True,
    }
    notes = "公開サイトマップから企業ページを巡回し、業種が小売・通販系の企業のホームページを取得します（robots.txt 準拠・低速）。ECプラットフォームが検出されたサイトのみ保存します。"


@register
class GBizInfoConnector(DirectoryConnector):
    key = "gbizinfo"
    label = "gBizINFO（経済産業省 法人データベース）"
    supported_methods = ("gbizinfo_api", "csv_import")
    default_config = {
        "methods": ["gbizinfo_api"],
        "gbizinfo_api": {
            "base_url": "https://api.info.gbiz.go.jp/hojin",
            "version": "v2",
            "names": ["通販", "ショップ", "ストア", "オンライン", "商店"],
            "limit": 1000,
            "max_pages": 2,
        },
        "require_ec_platform": True,
    }
    notes = "経済産業省 gBizINFO の公式APIで法人のホームページURLを取得し、ECサイトのみ保存します。APIトークン（無料登録）が必要です。"


@register
class TechDatabaseConnector(DirectoryConnector):
    key = "tech_database"
    label = "技術・ストアデータベース（Common Crawl）"
    supported_methods = ("commoncrawl", "csv_import")
    default_config = {
        "methods": ["commoncrawl"],
        "commoncrawl": {
            "patterns": ["*.shop-pro.jp", "*.thebase.in", "*.stores.jp", "*.ocnk.net", "*.easy-myshop.jp", "*.raku-uru.jp"],
            "max_hosts": 400,
            "pages_per_run": 1,
        },
    }
    notes = "Common Crawl の公開URLインデックスから、国内ホスティング型カートのショップを横断的に列挙します。"


@register
class GenericDirectoryConnector(DirectoryConnector):
    key = "generic_directory"
    label = "汎用ディレクトリ（設定ベース）"
    supported_methods = ("showcase", "sitemap_directory", "search_api", "csv_import")
    default_config = {"methods": ["showcase"], "showcase": {"pages": []}, "require_ec_platform": True}
    notes = "管理画面から URL・CSSセレクタ等を設定して、任意の公開ディレクトリを追加できます。"


@register
class GenericPlatformConnector(PlatformConnector):
    key = "generic_platform"
    label = "汎用ECプラットフォーム（設定ベース）"
    supported_methods = ("showcase", "commoncrawl", "search_api", "directory_fingerprint", "csv_import")
    default_config = {"methods": ["showcase"], "showcase": {"pages": []}}
    notes = "config.platform にプラットフォーム名を設定すると、新しい国内カートをコード変更なしで追加できます。"
