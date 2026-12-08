"""Initial Japanese discovery-source catalog.

Inserted once (by source_name); later edits made by administrators are never overwritten.
Foreign-origin platforms (Shopify, WooCommerce, Wix, BigCommerce ...) are intentionally absent.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors import get_connector_class
from app.models import ConnectionType as CT, DiscoverySource, SourceCategory as SC

# (source_name, category, source_url, connection_type, connector_key)
CATALOG: list[tuple[str, str, str | None, str, str]] = [
    # --- Japanese EC platforms
    ("MakeShop", SC.EC_PLATFORM, "https://www.makeshop.jp/main/case_study/", CT.SHOWCASE_CRAWL, "makeshop"),
    ("EC-CUBE", SC.EC_PLATFORM, "https://www.ec-cube.net/", CT.COMPOSITE, "eccube"),
    ("BASE", SC.EC_PLATFORM, "https://thebase.com/", CT.PUBLIC_DATASET, "base"),
    ("STORES", SC.EC_PLATFORM, "https://stores.fun/", CT.PUBLIC_DATASET, "stores"),
    ("カラーミーショップ", SC.EC_PLATFORM, "https://shop-pro.jp/", CT.PUBLIC_DATASET, "colorme"),
    ("futureshop", SC.EC_PLATFORM, "https://www.future-shop.jp/showcase/", CT.COMPOSITE, "futureshop"),
    ("ショップサーブ", SC.EC_PLATFORM, "https://www.shopserve.jp/", CT.COMPOSITE, "shopserve"),
    ("ebisumart", SC.EC_PLATFORM, "https://ebisumart.com/example.html", CT.SHOWCASE_CRAWL, "ebisumart"),
    ("ecbeing", SC.EC_PLATFORM, "https://www.ecbeing.net/", CT.COMPOSITE, "ecbeing"),
    ("ecforce", SC.EC_PLATFORM, "https://ecforce.team/", CT.COMPOSITE, "ecforce"),
    ("W2", SC.EC_PLATFORM, "https://www.w2solution.co.jp/", CT.COMPOSITE, "w2"),
    ("メルカート", SC.EC_PLATFORM, "https://mercart.jp/case/", CT.SHOWCASE_CRAWL, "mercart"),
    ("おちゃのこネット", SC.EC_PLATFORM, "https://www.ocnk.net/", CT.PUBLIC_DATASET, "ochanoko"),
    ("イージーマイショップ", SC.EC_PLATFORM, "https://www.easy-myshop.jp/example.html", CT.COMPOSITE, "easymyshop"),
    ("らくうるカート", SC.EC_PLATFORM, "https://raku-uru.jp/", CT.PUBLIC_DATASET, "rakuuru"),
    ("Welcart", SC.EC_PLATFORM, "https://www.welcart.com/", CT.COMPOSITE, "welcart"),
    ("Bカート", SC.EC_PLATFORM, "https://bcart.jp/", CT.PUBLIC_DATASET, "bcart"),
    ("aiship", SC.EC_PLATFORM, "https://www.aiship.jp/", CT.COMPOSITE, "aiship"),
    ("リピスト", SC.EC_PLATFORM, None, CT.COMPOSITE, "repist"),
    ("サブスクストア", SC.EC_PLATFORM, None, CT.COMPOSITE, "subscstore"),
    ("コマース21", SC.EC_PLATFORM, None, CT.COMPOSITE, "commerce21"),
    ("SI Web Shopping", SC.EC_PLATFORM, None, CT.COMPOSITE, "siwebshopping"),
    ("e-shopsカートS", SC.EC_PLATFORM, None, CT.SEARCH_API, "eshopscarts"),
    # --- Japanese marketplaces
    ("楽天市場", SC.MARKETPLACE, "https://www.rakuten.co.jp/", CT.OFFICIAL_API, "rakuten"),
    ("Yahoo!ショッピング", SC.MARKETPLACE, "https://shopping.yahoo.co.jp/", CT.OFFICIAL_API, "yahoo_shopping"),
    ("au PAY マーケット", SC.MARKETPLACE, "https://wowma.jp/", CT.SEARCH_API, "aupay_market"),
    ("メルカリShops", SC.MARKETPLACE, "https://mercari-shops.com/", CT.SEARCH_API, "mercari_shops"),
    # --- Japanese website discovery directories
    ("EC INSIGHT", SC.DIRECTORY, None, CT.MANUAL_IMPORT, "ecinsight"),
    ("アポツム", SC.DIRECTORY, "https://apotsumu.com/", CT.SITEMAP_DIRECTORY, "apotsumu"),
    ("gBizINFO（国内法人ディレクトリ）", SC.DIRECTORY, "https://info.gbiz.go.jp/", CT.OFFICIAL_API, "gbizinfo"),
    ("国内技術・ストアデータベース（Common Crawl）", SC.DIRECTORY, "https://index.commoncrawl.org/", CT.PUBLIC_DATASET, "tech_database"),
]


def seed_sources(db: Session) -> int:
    existing = set(db.scalars(select(DiscoverySource.source_name)))
    added = 0
    for order, (name, cat, url, ctype, key) in enumerate(CATALOG):
        if name in existing:
            continue
        cls = get_connector_class(key)
        db.add(
            DiscoverySource(
                source_name=name,
                source_category=cat,
                source_url=url,
                country="JP",
                connection_type=ctype,
                connector_key=key,
                config={},
                state={},
                description=cls.notes if cls else None,
                enabled=True,
                sort_order=order,
            )
        )
        added += 1
    db.commit()
    return added
