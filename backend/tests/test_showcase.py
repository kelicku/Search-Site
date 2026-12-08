"""Showcase strategy parsing, with a stub fetcher (no network)."""

from app.config import Settings
from app.connectors.base import ConnectorContext
from app.connectors.catalog import MakeShopConnector
from app.http.fetcher import FetchResult

LISTING = """
<html><head><meta charset="utf-8"></head><body>
<header><a href="https://group-company.example.co.jp/">グループ会社</a></header>
<ul>
 <li class="contents-list"><a href="https://store-a.jp/" class="shop-link-wrap"><img alt="ストアA"></a>
   <p><a href="https://store-a.jp/">ストアA</a></p></li>
 <li class="contents-list"><a href="http://www.store-b.co.jp/index.html"><img alt="ストアBのショップ画像"></a></li>
 <li class="contents-list"><a href="https://www.makeshop.jp/main/plan/">プラン</a></li>
 <li class="contents-list"><a href="https://www.instagram.com/x">Instagram</a></li>
</ul>
<footer><a href="https://recruit.example.jp/">採用</a></footer>
</body></html>
"""


class StubFetcher:
    def get(self, url, **kw):
        return FetchResult(url=url, final_url=url, status_code=200, text=LISTING, content_type="text/html")

    def render(self, url, **kw):
        return self.get(url)


def make_ctx(config):
    return ConnectorContext(
        fetcher=StubFetcher(), settings=Settings(), config=config, source_id=1, source_name="MakeShop",
        source_url=None, state={}, payload={}, log=lambda *_: None, should_stop=lambda: False,
    )


def test_showcase_extracts_store_links_only():
    cfg = MakeShopConnector.effective_config({"methods": ["showcase"]})
    conn = MakeShopConnector(make_ctx(cfg))
    cands = list(conn.discover())
    urls = [c.url for c in cands]
    assert urls == ["https://store-a.jp/", "http://www.store-b.co.jp/"]
    names = {c.url: c.store_name for c in cands}
    assert names["https://store-a.jp/"] == "ストアA"
    assert names["http://www.store-b.co.jp/"] == "ストアB"
    assert conn.outcomes[0].status == "ok"


def test_missing_credentials_are_reported_not_faked():
    from app.connectors.catalog import RakutenConnector

    conn = RakutenConnector(make_ctx(RakutenConnector.effective_config({})))
    problems = conn.requirements()
    assert problems and "RAKUTEN" in problems[0]
    assert list(conn.discover()) == []
    assert conn.outcomes[0].status == "skipped"
