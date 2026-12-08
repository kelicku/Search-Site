"""Offline unit tests for the pure logic (no network, no database)."""

from app.http.robots import RobotsTxt
from app.platforms.detector import detect_platform
from app.services.contacts import extract_emails, has_contact_form, rank_contact_links
from app.urls import first_path_segment_url, normalize_url, url_key

UA = "JPStoreDiscoveryBot/1.0"


# ------------------------------------------------------------------ URLs
def test_normalize_url_basic():
    assert normalize_url("HTTP://WWW.Example.CO.JP/index.html?utm_source=x#top") == "http://www.example.co.jp/"
    assert normalize_url("example.jp/shop") == "https://example.jp/shop"
    assert normalize_url("//cdn.example.jp/a") == "https://cdn.example.jp/a"
    assert normalize_url("/contact", base="https://shop.example.jp/a/b") == "https://shop.example.jp/contact"


def test_normalize_url_rejects_invalid_and_private():
    for bad in ["mailto:a@b.jp", "javascript:void(0)", "ftp://x.jp", "http://localhost/", "http://192.168.0.1/", "http://10.0.0.1/", "not a url", ""]:
        assert normalize_url(bad) is None, bad


def test_url_key_dedupes_scheme_and_www():
    assert url_key("https://www.shop.jp/") == url_key("http://shop.jp")
    assert url_key("https://www.rakuten.co.jp/abc/") != url_key("https://www.rakuten.co.jp/xyz/")


def test_first_path_segment():
    assert first_path_segment_url("https://www.rakuten.co.jp/shopx/item/123/") == "https://www.rakuten.co.jp/shopx/"


# ------------------------------------------------------------------ robots
def test_robots_rfc9309():
    r = RobotsTxt.parse(
        "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /company?\nDisallow: /*.pdf$\n"
        "Disallow: /private/\nAllow: /private/ok/\nCrawl-delay: 4\n"
    )
    assert r.can_fetch(UA, "https://x.jp/company/123")  # stdlib robotparser gets this wrong
    assert not r.can_fetch(UA, "https://x.jp/company?id=1")
    assert not r.can_fetch(UA, "https://x.jp/files/a.pdf")
    assert r.can_fetch(UA, "https://x.jp/files/a.pdf?x=1")
    assert not r.can_fetch(UA, "https://x.jp/private/a")
    assert r.can_fetch(UA, "https://x.jp/private/ok/a")
    assert r.crawl_delay(UA) == 4
    assert not r.can_fetch("GPTBot", "https://x.jp/")


def test_robots_specific_group_wins():
    r = RobotsTxt.parse("User-agent: *\nDisallow: /\n\nUser-agent: JPStoreDiscoveryBot\nAllow: /\n")
    assert r.can_fetch(UA, "https://x.jp/anything")


# ------------------------------------------------------------------ platform detection
def test_detect_hosted_by_host():
    assert detect_platform("https://abc.thebase.in/").platform == "BASE"
    assert detect_platform("https://abc.shop-pro.jp/").platform == "カラーミーショップ"
    assert detect_platform("https://www.rakuten.co.jp/abc/").platform == "楽天市場"
    assert detect_platform("https://store.shopping.yahoo.co.jp/abc/").platform == "Yahoo!ショッピング"


def test_detect_by_html():
    html = '<link href="https://gigaplus.makeshop.jp/x/css.css"><a href="/shopdetail/000000000123/">x</a>'
    d = detect_platform("https://shop.example.jp/", html)
    assert d.platform == "MakeShop" and d.evidence
    html = '<script src="/html/template/default/js/function.js"></script>'
    assert detect_platform("https://shop.example.jp/", html).platform == "EC-CUBE"
    assert detect_platform("https://shop.example.jp/", "", cookies=["eccube"]).platform == "EC-CUBE"


def test_detect_none_for_plain_site():
    assert detect_platform("https://corp.example.jp/", "<html><body>会社案内</body></html>").platform is None


# ------------------------------------------------------------------ contacts
def test_extract_emails_published_only():
    html = """
    <a href="mailto:Info@Shop-Example.jp?subject=hi">メール</a>
    <p>お問い合わせ：support＠shop-example.jp</p>
    <p>info[at]hidden.jp</p>
    <span class="__cf_email__" data-cfemail="abc">[email protected]</span>
    <img src="logo@2x.png"><p>example@example.com</p>
    <script>var e="script@shop-example.jp"</script>
    """
    emails = extract_emails(html)
    assert emails == ["info@shop-example.jp", "support@shop-example.jp"]


def test_contact_form_detection():
    assert has_contact_form('<form action="/contact/send"><textarea name="body"></textarea></form>')
    assert not has_contact_form('<form action="/search"><input name="q"></form>')


def test_rank_contact_links_prefers_legal_and_contact():
    html = """
    <a href="/item/1">商品</a>
    <a href="/html/law.html">特定商取引法に基づく表記</a>
    <a href="/contact/">お問い合わせ</a>
    <a href="https://other.example.com/contact">外部</a>
    """
    links = rank_contact_links(html, "https://shop.example.jp/")
    urls = [u for _, u, _, _ in links]
    assert urls[0] == "https://shop.example.jp/html/law.html"
    assert "https://shop.example.jp/contact/" in urls
    assert all("other.example.com" not in u for u in urls)
    assert all("/item/1" not in u for u in urls)


def test_loose_patterns_do_not_false_positive():
    html = '<div class="item-cart web-cart"><a href="/x">colormen</a></div>'
    assert detect_platform("https://shop.example.jp/", html).platform is None


def test_source_hint_beats_weak_detection():
    from app.platforms.detector import resolve_platform

    assert resolve_platform("Welcart", "ebisumart", 0.5) == "ebisumart"
    assert resolve_platform("MakeShop", "ebisumart", 0.95) == "MakeShop"  # strong evidence wins (store migrated)
    assert resolve_platform("ecbeing", "メルカート", 0.9) == "メルカート"
    assert resolve_platform(None, "BASE") == "BASE"
