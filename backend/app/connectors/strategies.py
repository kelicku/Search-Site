"""Discovery methods (strategies) shared by the source-specific connectors.

Every method only uses access that the source makes publicly available or that its
operator grants through an official API: official showcase pages (robots.txt checked),
documented APIs with the user's own credentials, public datasets, public sitemaps, or CSV
exports the user is entitled to. Nothing here bypasses logins, CAPTCHAs or blocks; an HTTP
403/robots disallow is reported as "unavailable" instead of being worked around.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from app.connectors.base import BaseConnector, Candidate, ConnectorError, SourceUnavailable, method
from app.urls import (
    first_path_segment_url,
    host_of,
    is_excluded_host,
    normalize_url,
    same_site,
    site_root,
)

GENERIC_LINK_TEXT = re.compile(
    r"^(ショップを見る|サイトを見る|サイトへ|ショップへ|公式サイト|公式サイトへ|ホームページ|詳しく見る|詳細を見る|詳細|もっと見る|"
    r"view|visit|more|website|official site|shop|ショップ|ストア|オンラインショップ|こちら|click|→|>|》)$",
    re.I,
)


def _describe_fetch_error(res) -> str:
    if res.blocked_by_robots:
        return "robots.txt によりクロールが許可されていません。"
    if res.status_code in (401, 403):
        return f"アクセスが拒否されました（HTTP {res.status_code}）。自動取得は許可されていません。"
    if res.status_code == 404:
        return "ページが見つかりません（HTTP 404）。ソース設定のURLを確認してください。"
    if res.status_code:
        return f"HTTP {res.status_code}"
    return res.error or "不明なエラー"


def _clean_name(text: str | None) -> str | None:
    if not text:
        return None
    t = re.sub(r"\s+", " ", text).strip(" 　|｜-–—:：")
    t = re.sub(r"\s*(のショップ画像|のサイト画像|のトップ画像|のバナー|のロゴ|の画像|ロゴ画像|バナー画像|サムネイル)$", "", t).strip()
    if not t or len(t) > 120 or GENERIC_LINK_TEXT.match(t) or re.match(r"^(https?://|www\.)", t, re.I):
        return None
    return t


def _anchor_name(a) -> str | None:
    name = _clean_name(a.get_text(" ", strip=True))
    if name:
        return name
    img = a.find("img")
    if img is not None:
        name = _clean_name(img.get("alt"))
        if name:
            return name
    return _clean_name(a.get("title"))


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _fetch_page(conn: BaseConnector, url: str, render_js: bool = False):
    f = conn.ctx.fetcher
    return f.render(url) if render_js else f.get(url)


# ============================================================================ showcase
@method("showcase", "公式導入事例・ショーケースページ")
def showcase(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    """Extract outbound store links from an official showcase / case-study listing.

    params:
      pages: [listing URLs]
      link_selector: CSS selector for candidate anchors (default: all anchors)
      strip_layout: remove header/footer/nav before extraction (default true)
      detail_link_pattern: regex; follow matching internal links and read the store URL there
      max_detail_pages, max_listing_pages, follow_pagination, render_js, exclude_domains
    """
    pages = list(p.get("pages") or [])
    render_js = bool(p.get("render_js"))
    selector = p.get("link_selector")
    strip_layout = p.get("strip_layout", True)
    exclude = tuple(p.get("exclude_domains") or ())
    detail_rx = re.compile(p["detail_link_pattern"]) if p.get("detail_link_pattern") else None
    max_detail = int(p.get("max_detail_pages", 200))
    max_listing = int(p.get("max_listing_pages", 20))
    follow_pagination = bool(p.get("follow_pagination", False))

    best_names: dict[str, str | None] = {}
    order: list[str] = []
    detail_urls: list[str] = []
    seen_listing: set[str] = set()
    failures: list[str] = []

    def consider(href: str, name: str | None, page_url: str, extra: dict | None = None):
        url = normalize_url(href, base=page_url)
        if not url:
            return
        host = host_of(url)
        if same_site(url, page_url) or is_excluded_host(host, exclude):
            return
        if conn.platform and _is_vendor_url(url, page_url):
            return
        root = url if p.get("keep_path") else site_root(url)
        if root not in best_names:
            order.append(root)
            best_names[root] = name
        elif not best_names[root] and name:
            best_names[root] = name

    queue = list(pages)
    while queue and len(seen_listing) < max_listing:
        if conn.ctx.should_stop():
            return
        page_url = queue.pop(0)
        if page_url in seen_listing:
            continue
        seen_listing.add(page_url)
        res = _fetch_page(conn, page_url, render_js)
        if not res.ok or not res.text:
            failures.append(f"{page_url}: {_describe_fetch_error(res)}")
            conn.ctx.log("warning", f"取得失敗 {page_url}: {_describe_fetch_error(res)}")
            continue
        base = res.final_url or page_url
        soup = _soup(res.text)
        if strip_layout:
            for tag in soup.select("header, footer, nav, script, style, noscript"):
                tag.decompose()
        anchors = soup.select(selector) if selector else soup.find_all("a", href=True)
        for a in anchors:
            href = a.get("href")
            if not href:
                continue
            absu = urljoin(base, href)
            if detail_rx and same_site(absu, base) and detail_rx.search(absu):
                if absu not in detail_urls and len(detail_urls) < max_detail:
                    detail_urls.append(absu)
                continue
            consider(href, _anchor_name(a), base)
        if follow_pagination:
            nxt = soup.select_one(p.get("next_selector") or "a[rel=next], link[rel=next]")
            if nxt is not None and nxt.get("href"):
                queue.append(urljoin(base, nxt["href"]))

    # Detail pages: one store per page.
    for durl in detail_urls:
        if conn.ctx.should_stop():
            return
        res = _fetch_page(conn, durl, render_js)
        if not res.ok:
            conn.ctx.log("warning", f"詳細ページ取得失敗 {durl}: {_describe_fetch_error(res)}")
            continue
        base = res.final_url or durl
        soup = _soup(res.text)
        for tag in soup.select("header, footer, nav, script, style, noscript"):
            tag.decompose()
        h1 = soup.find("h1")
        page_name = _clean_name(h1.get_text(" ", strip=True)) if h1 else None
        picked = None
        for a in soup.find_all("a", href=True):
            u = normalize_url(a["href"], base=base)
            if not u or same_site(u, base) or is_excluded_host(host_of(u), exclude):
                continue
            ctx_text = (a.get_text(" ", strip=True) + " " + (a.parent.get_text(" ", strip=True) if a.parent else ""))[:200]
            if re.search(r"URL|サイト|ショップ|公式|ホームページ|ストア|shop|site", ctx_text, re.I):
                picked = (a["href"], _anchor_name(a) or page_name)
                break
            if picked is None:
                picked = (a["href"], _anchor_name(a) or page_name)
        if picked:
            consider(picked[0], picked[1], base)

    if not order and failures and len(failures) >= len(seen_listing):
        raise SourceUnavailable("; ".join(failures[:3]))

    for root in order:
        # Listed by the platform vendor itself -> the vendor's platform is the source hint.
        yield Candidate(url=root, store_name=best_names[root], platform_hint=p.get("platform_hint", conn.platform),
                        metadata={"listed_on": pages[0] if pages else None})


def _is_vendor_url(url: str, page_url: str) -> bool:
    # links to the vendor's own sister domains (e.g. makeshop.co.jp vs makeshop.jp)
    a = host_of(url).split(".")
    b = host_of(page_url).split(".")
    core_a = a[-3] if len(a) >= 3 and a[-2] in ("co", "or", "ne", "ac", "go") else (a[-2] if len(a) >= 2 else "")
    core_b = b[-3] if len(b) >= 3 and b[-2] in ("co", "or", "ne", "ac", "go") else (b[-2] if len(b) >= 2 else "")
    return bool(core_a) and core_a == core_b


# ============================================================================ Common Crawl
CC_COLLINFO = "https://index.commoncrawl.org/collinfo.json"
DEFAULT_RESERVED_SUBDOMAINS = {
    "www", "img", "image", "images", "static", "assets", "cdn", "admin", "help", "support", "api",
    "cart", "mail", "blog", "news", "app", "apps", "secure", "login", "dev", "staging", "test",
    "shop", "media", "info", "docs", "status", "partner", "partners", "careers", "recruit",
}


@method("commoncrawl", "Common Crawl 公開インデックス")
def commoncrawl(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    """Enumerate store subdomains of hosted platforms (e.g. *.thebase.in) from the public
    Common Crawl URL index. Progress is persisted per pattern so later runs continue."""
    f = conn.ctx.fetcher
    patterns = p.get("patterns") or []
    if not patterns:
        raise SourceUnavailable("patterns（例: *.thebase.in）が設定されていません。")
    max_hosts = int(p.get("max_hosts", 300))
    pages_per_run = int(p.get("pages_per_run", 1))
    reserved = set(DEFAULT_RESERVED_SUBDOMAINS) | set(p.get("exclude_subdomains") or [])
    platform = p.get("platform") or conn.platform

    res = f.get(CC_COLLINFO, check_robots=False, timeout=60)
    try:
        collections = json.loads(res.text) if res.ok else None
    except ValueError:
        collections = None
    if not collections:
        raise ConnectorError(f"Common Crawl のインデックス一覧を取得できません（{_describe_fetch_error(res)}）。")
    first = next((i for i, c in enumerate(collections) if c["id"] == p.get("collection")), 0)
    candidates_colls = collections[first:first + int(p.get("fallback_collections", 3))]

    seen: set[str] = set()
    state = conn.ctx.state.setdefault("commoncrawl", {})
    any_success = False
    errors: list[str] = []
    for pattern in patterns:
        suffix = pattern.lstrip("*.")
        for coll in candidates_colls:
            if conn.ctx.should_stop() or len(seen) >= max_hosts:
                break
            cdx = coll["cdx-api"]
            key = f"{coll['id']}|{pattern}"
            r, meta = f.get_json(cdx, params={"url": pattern, "output": "json", "showNumPages": "true"}, min_delay=2.0)
            if not r.ok or not isinstance(meta, dict):
                errors.append(f"{coll['id']} {pattern}: {_describe_fetch_error(r)}")
                conn.ctx.log("warning", f"{coll['id']} {pattern}: インデックスに接続できません（{_describe_fetch_error(r)}）。別のスナップショットを試します。")
                continue
            total_pages = int(meta.get("pages", 0))
            start = int(state.get(key, 0))
            if start >= total_pages:
                start = 0  # wrapped around: start again (known hosts are deduplicated)
            pattern_ok = False
            for page in range(start, min(start + pages_per_run, total_pages)):
                if conn.ctx.should_stop() or len(seen) >= max_hosts:
                    break
                conn.ctx.log("info", f"{pattern}: {coll['id']} インデックス {page + 1}/{total_pages} ページを読み込み中…")
                rr = f.get(cdx, check_robots=False, params={"url": pattern, "output": "json", "fl": "url", "page": page}, timeout=120)
                if not rr.ok:
                    errors.append(f"{coll['id']} {pattern} p{page}: {_describe_fetch_error(rr)}")
                    conn.ctx.log("warning", f"{pattern} page {page}: {_describe_fetch_error(rr)}")
                    continue
                pattern_ok = any_success = True
                state[key] = page + 1
                for line in rr.text.splitlines():
                    try:
                        u = json.loads(line).get("url", "")
                    except ValueError:
                        continue
                    host = host_of(u if "://" in u else "https://" + u)
                    if not host.endswith("." + suffix):
                        continue
                    sub = host[: -len(suffix) - 1]
                    if not sub or "." in sub or sub in reserved or host in seen:
                        continue
                    seen.add(host)
                    yield Candidate(url=f"https://{host}/", platform_hint=platform, metadata={"cc_collection": coll["id"]})
                    if len(seen) >= max_hosts:
                        break
            if pattern_ok:
                break  # this pattern succeeded on this snapshot; go to next pattern
    if not any_success and errors:
        raise ConnectorError("Common Crawl インデックスが応答しません（混雑時は時間をおいて再実行してください）: " + "; ".join(errors[:3]))


# ============================================================================ search API
@method("search_api", "検索API（Brave / Google Programmable Search）")
def search_api(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    s = conn.ctx.settings
    f = conn.ctx.fetcher
    queries = p.get("queries") or []
    per_query = int(p.get("max_results_per_query", 50))
    url_mode = p.get("url_mode", "host_root")
    exclude = tuple(p.get("exclude_domains") or ())
    require = p.get("require_platform", True) and conn.platform
    seen: set[str] = set()
    provider = p.get("provider") or ("brave" if s.brave_api_key else "google_cse")

    def to_url(u: str) -> str | None:
        n = normalize_url(u)
        if not n:
            return None
        if url_mode == "first_path_segment":
            return first_path_segment_url(n)
        if url_mode == "as_is":
            return n
        return site_root(n)

    for q in queries:
        got = 0
        offset = 0
        while got < per_query and not conn.ctx.should_stop():
            if provider == "brave":
                params = {"q": q, "count": 20, "offset": offset, "country": p.get("country", "JP"), **(p.get("extra_params") or {})}
                r, data = f.get_json("https://api.search.brave.com/res/v1/web/search", params=params,
                                     headers={"X-Subscription-Token": s.brave_api_key}, min_delay=1.1)
                if r.status_code in (401, 403):
                    raise SourceUnavailable(f"Brave Search API 認証エラー（HTTP {r.status_code}）")
                results = [(x.get("url"), x.get("title")) for x in ((data or {}).get("web") or {}).get("results", [])] if isinstance(data, dict) else []
                offset += 1
                last = offset >= 10
            else:
                params = {"key": s.google_cse_api_key, "cx": s.google_cse_cx, "q": q, "num": 10, "start": offset * 10 + 1,
                          "gl": "jp", "lr": "lang_ja", **(p.get("extra_params") or {})}
                r, data = f.get_json("https://www.googleapis.com/customsearch/v1", params=params, min_delay=1.0)
                if r.status_code in (401, 403):
                    raise SourceUnavailable(f"Google Programmable Search API 認証エラー（HTTP {r.status_code}）")
                results = [(x.get("link"), x.get("title")) for x in (data or {}).get("items", [])] if isinstance(data, dict) else []
                offset += 1
                last = offset * 10 + 1 > 91
            if not r.ok:
                conn.ctx.log("warning", f"検索API エラー「{q}」: {_describe_fetch_error(r)}")
                break
            if not results:
                break
            for url, title in results:
                u = to_url(url or "")
                if not u or u in seen or is_excluded_host(host_of(u), exclude):
                    continue
                seen.add(u)
                got += 1
                yield Candidate(
                    url=u,
                    store_name=_clean_name((title or "").split("|")[0].split("｜")[0]),
                    platform_hint=p.get("platform_hint"),
                    required_platform=conn.platform if require else None,
                    metadata={"query": q},
                )
            if last:
                break


# ============================================================================ Rakuten
@method("rakuten_api", "楽天ウェブサービス 商品検索API")
def rakuten_api(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    s = conn.ctx.settings
    f = conn.ctx.fetcher
    endpoint = p.get("endpoint", "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20220601")
    keywords = p.get("keywords") or []
    genre_ids = p.get("genre_ids") or []
    if not keywords and not genre_ids:
        raise SourceUnavailable("keywords または genre_ids を設定してください。")
    max_pages = min(int(p.get("max_pages", 10)), 100)
    loc = p.get("access_key_location", "header")
    headers = {}
    if loc in ("header", "both"):
        headers["accessKey"] = s.rakuten_access_key
    if s.rakuten_referer:
        headers["Referer"] = s.rakuten_referer
        headers["Origin"] = s.rakuten_referer.rstrip("/")
    seen: set[str] = set()
    searches = [("keyword", k) for k in keywords] + [("genreId", g) for g in genre_ids]
    for field, value in searches:
        for page in range(1, max_pages + 1):
            if conn.ctx.should_stop():
                return
            params = {"applicationId": s.rakuten_application_id, field: value, "page": page, "hits": 30,
                      "formatVersion": 2, "format": "json", "elements": "shopName,shopCode,shopUrl"}
            if loc in ("query", "both"):
                params["accessKey"] = s.rakuten_access_key
            r, data = f.get_json(endpoint, params=params, headers=headers, min_delay=1.5)
            if r.status_code in (400, 401, 403):
                desc = (data or {}).get("error_description") if isinstance(data, dict) else None
                raise SourceUnavailable(f"楽天API エラー（HTTP {r.status_code}）: {desc or r.error}")
            if not r.ok or not isinstance(data, dict):
                conn.ctx.log("warning", f"楽天API 取得失敗 {field}={value} page={page}: {_describe_fetch_error(r)}")
                break
            items = data.get("Items") or []
            for it in items:
                item = it.get("Item", it) if isinstance(it, dict) else {}
                code = item.get("shopCode")
                shop_url = item.get("shopUrl") or (f"https://www.rakuten.co.jp/{code}/" if code else None)
                if not shop_url or (code or shop_url) in seen:
                    continue
                seen.add(code or shop_url)
                u = normalize_url(shop_url)
                if not u:
                    continue
                yield Candidate(url=first_path_segment_url(u), store_name=item.get("shopName"), platform_hint="楽天市場",
                                metadata={"shop_code": code, "query": f"{field}={value}"})
            if page >= int(data.get("pageCount") or 0):
                break


# ============================================================================ Yahoo
@method("yahoo_api", "Yahoo!ショッピング 商品検索API (v3)")
def yahoo_api(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    s = conn.ctx.settings
    f = conn.ctx.fetcher
    endpoint = p.get("endpoint", "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch")
    queries = p.get("queries") or []
    if not queries:
        raise SourceUnavailable("queries を設定してください。")
    results = min(int(p.get("results", 50)), 50)
    max_total = min(int(p.get("max_items_per_query", 1000)), 1000)
    seen: set[str] = set()
    for q in queries:
        start = 1
        while start + results - 1 <= max_total:
            if conn.ctx.should_stop():
                return
            r, data = f.get_json(endpoint, params={"appid": s.yahoo_app_id, "query": q, "results": results, "start": start}, min_delay=1.1)
            if r.status_code in (400, 401, 403):
                msg = ((data or {}).get("Error") or {}).get("Message") if isinstance(data, dict) else None
                raise SourceUnavailable(f"Yahoo!ショッピングAPI エラー（HTTP {r.status_code}）: {msg or r.error}")
            if not r.ok or not isinstance(data, dict):
                conn.ctx.log("warning", f"Yahoo API 取得失敗「{q}」start={start}: {_describe_fetch_error(r)}")
                break
            hits = data.get("hits") or []
            for h in hits:
                seller = h.get("seller") or {}
                sid = seller.get("sellerId")
                url = seller.get("url") or (f"https://store.shopping.yahoo.co.jp/{sid}/" if sid else None)
                if not url or (sid or url) in seen:
                    continue
                seen.add(sid or url)
                u = normalize_url(url)
                if u:
                    yield Candidate(url=first_path_segment_url(u), store_name=seller.get("name"), platform_hint="Yahoo!ショッピング",
                                    metadata={"seller_id": sid, "query": q})
            if len(hits) < results:
                break
            start += results


# ============================================================================ gBizINFO
@method("gbizinfo_api", "gBizINFO 法人情報API（経済産業省）")
def gbizinfo_api(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    s = conn.ctx.settings
    f = conn.ctx.fetcher
    base = p.get("base_url", "https://api.info.gbiz.go.jp/hojin").rstrip("/")
    version = p.get("version", "v2")
    names = p.get("names") or []
    if not names:
        raise SourceUnavailable("names（法人名の検索キーワード）を設定してください。")
    limit = min(int(p.get("limit", 1000)), 5000)
    max_pages = min(int(p.get("max_pages", 3)), 10)
    keywords = [k.lower() for k in (p.get("business_keywords") or [])]
    extra = p.get("extra_params") or {}
    prefectures = p.get("prefectures") or [None]
    seen: set[str] = set()
    for name in names:
        for pref in prefectures:
            for page in range(1, max_pages + 1):
                if conn.ctx.should_stop():
                    return
                params = {"name": name, "page": page, "limit": limit, **extra}
                if pref:
                    params["prefecture"] = pref
                r, data = f.get_json(f"{base}/{version}/hojin", params=params,
                                     headers={"X-hojinInfo-api-token": s.gbizinfo_api_token}, min_delay=1.0)
                if r.status_code in (401, 403):
                    raise SourceUnavailable(f"gBizINFO API 認証エラー（HTTP {r.status_code}）。トークンを確認してください。")
                if not r.ok or not isinstance(data, dict):
                    conn.ctx.log("warning", f"gBizINFO 取得失敗 name={name} page={page}: {_describe_fetch_error(r)}")
                    break
                infos = data.get("hojin-infos") or []
                for info in infos:
                    url = info.get("company_url")
                    if not url or info.get("close_date"):
                        continue
                    if keywords:
                        blob = json.dumps(info, ensure_ascii=False).lower()
                        if not any(k in blob for k in keywords):
                            continue
                    u = normalize_url(url)
                    if not u:
                        continue
                    root = site_root(u) if p.get("root_only", True) else u
                    if root in seen:
                        continue
                    seen.add(root)
                    yield Candidate(url=root, store_name=info.get("name"),
                                    metadata={"corporate_number": info.get("corporate_number"), "location": info.get("location")})
                if len(infos) < limit:
                    break


# ============================================================================ sitemap directory
def _iter_sitemap_locs(conn: BaseConnector, url: str) -> list[str]:
    res = conn.ctx.fetcher.get(url)
    if not res.ok:
        raise SourceUnavailable(f"サイトマップを取得できません {url}: {_describe_fetch_error(res)}")
    try:
        root = ElementTree.fromstring(res.text.encode("utf-8"))
    except ElementTree.ParseError as exc:
        raise ConnectorError(f"サイトマップの解析に失敗しました: {exc}") from exc
    return [el.text.strip() for el in root.iter() if el.tag.endswith("loc") and el.text]


def _label_value_pairs(soup: BeautifulSoup) -> list[tuple[str, object]]:
    pairs = []
    for dt in soup.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        if dd is not None:
            pairs.append((dt.get_text(" ", strip=True), dd))
    for th in soup.find_all("th"):
        td = th.find_next_sibling("td")
        if td is not None:
            pairs.append((th.get_text(" ", strip=True), td))
    return pairs


def _directory_pages(conn: BaseConnector, p: dict, required_platform: str | None) -> Iterator[Candidate]:
    index_url = p.get("sitemap_index")
    if not index_url:
        raise SourceUnavailable("sitemap_index が設定されていません。")
    page_rx = re.compile(p.get("page_url_pattern", r"/company/\d+"))
    skip_rx = re.compile(p["skip_sitemap_pattern"]) if p.get("skip_sitemap_pattern") else None
    website_labels = p.get("website_labels") or ["ホームページ", "URL", "Webサイト", "ウェブサイト", "公式サイト"]
    industry_labels = p.get("industry_labels") or ["業種", "事業の概要", "営業品目", "事業内容"]
    keywords = p.get("industry_keywords") or []
    name_keywords = p.get("name_keywords") or []
    max_pages = int(p.get("max_pages_per_run", 200))
    title_split = p.get("title_split", "｜")

    state = conn.ctx.state.setdefault(f"sitemap:{index_url}", {"sitemap": 0, "offset": 0})
    children = [u for u in _iter_sitemap_locs(conn, index_url) if not (skip_rx and skip_rx.search(u))]
    if not children:
        raise SourceUnavailable("サイトマップに子サイトマップがありません。")
    scanned = matched = 0
    while scanned < max_pages and not conn.ctx.should_stop():
        si = state["sitemap"] % len(children)
        locs = [u for u in _iter_sitemap_locs(conn, children[si]) if page_rx.search(u)]
        offset = state["offset"]
        if offset >= len(locs):
            state["sitemap"] = si + 1
            state["offset"] = 0
            if state["sitemap"] >= len(children):
                state["sitemap"] = 0
                conn.ctx.log("info", "ディレクトリを一巡しました。次回は先頭から再走査します。")
                return
            continue
        for page_url in locs[offset:]:
            if scanned >= max_pages or conn.ctx.should_stop():
                break
            scanned += 1
            state["offset"] = state.get("offset", 0) + 1
            res = conn.ctx.fetcher.get(page_url)
            if not res.ok:
                continue
            soup = _soup(res.text)
            pairs = _label_value_pairs(soup)
            site = None
            industry_text = ""
            for label, node in pairs:
                if any(lbl == label or lbl in label for lbl in website_labels) and site is None:
                    a = node.find("a", href=True)
                    site = a["href"] if a else node.get_text(strip=True)
                if any(lbl in label for lbl in industry_labels):
                    industry_text += " " + node.get_text(" ", strip=True)
            if not site:
                continue
            title = soup.title.get_text(strip=True) if soup.title else ""
            h1 = soup.find("h1")
            if title_split and title_split in title:
                name = _clean_name(title.split(title_split)[0])
            else:
                name = _clean_name(h1.get_text("", strip=True) if h1 else title)
            if keywords or name_keywords:
                hit = any(k in industry_text for k in keywords) or any(k in (name or "") for k in name_keywords)
                if not hit:
                    continue
            u = normalize_url(site)
            if not u:
                continue
            matched += 1
            yield Candidate(url=site_root(u), store_name=name, required_platform=required_platform,
                            metadata={"directory_page": page_url, "industry": industry_text.strip()[:200]})
        if conn.ctx.should_stop():
            break
    conn.ctx.log("info", f"ディレクトリ {scanned} ページを走査し、条件に合う {matched} 件を抽出しました（続きは次回実行時）。")


@method("sitemap_directory", "公開企業ディレクトリ（サイトマップ経由）")
def sitemap_directory(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    yield from _directory_pages(conn, p, required_platform=None)


@method("directory_fingerprint", "企業ディレクトリ＋プラットフォーム判定")
def directory_fingerprint(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    """Take company websites from a public directory and keep only those whose homepage
    fingerprint matches this connector's platform."""
    if not conn.platform:
        raise SourceUnavailable("プラットフォームが定義されていないコネクタでは使用できません。")
    yield from _directory_pages(conn, p, required_platform=conn.platform)


# ============================================================================ CSV import
URL_COLUMNS = ("website_url", "url", "URL", "ウェブサイト", "ウェブサイトURL", "サイトURL", "ホームページ", "Webサイト", "website")
NAME_COLUMNS = ("store_name", "name", "店舗名", "ショップ名", "会社名", "企業名", "サイト名", "Store Name")


@method("csv_import", "CSVインポート（契約データのエクスポート等）")
def csv_import(conn: BaseConnector, p: dict) -> Iterator[Candidate]:
    rows = conn.ctx.payload.get("rows") or []
    url_col = p.get("url_column")
    name_col = p.get("name_column")
    for row in rows:
        url = row.get(url_col) if url_col else next((row[c] for c in URL_COLUMNS if row.get(c)), None)
        name = row.get(name_col) if name_col else next((row[c] for c in NAME_COLUMNS if row.get(c)), None)
        if not url:
            continue
        yield Candidate(url=url, store_name=(name or "").strip() or None,
                        required_platform=conn.platform if p.get("require_platform") else None,
                        metadata={"imported": True})
