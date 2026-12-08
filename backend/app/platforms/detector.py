"""E-commerce platform identification from a store's URL, HTML, headers and cookie names.

Signatures are data, so new platforms can be added here without touching the pipeline.
Each match accumulates a score; the best platform above the threshold wins and the
matching evidence is returned so users can see *why* a platform was assigned.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlatformSignature:
    name: str
    hosts: tuple[str, ...] = ()  # regexes against the hostname (decisive)
    html: tuple[str, ...] = ()  # regexes against raw HTML (case-insensitive)
    headers: tuple[str, ...] = ()  # regexes against "name: value" header lines
    cookies: tuple[str, ...] = ()  # regexes against cookie names
    url: tuple[str, ...] = ()  # regexes against the full final URL


@dataclass
class Detection:
    platform: str | None
    confidence: float = 0.0
    evidence: list[str] = field(default_factory=list)


SIGNATURES: tuple[PlatformSignature, ...] = (
    # ---- Japanese marketplaces (host based) ---------------------------------
    PlatformSignature("楽天市場", hosts=(r"(^|\.)rakuten\.co\.jp$", r"(^|\.)rakuten\.ne\.jp$")),
    PlatformSignature("Yahoo!ショッピング", hosts=(r"^store\.shopping\.yahoo\.co\.jp$", r"^shopping\.geocities\.jp$", r"^paypaymall\.yahoo\.co\.jp$")),
    PlatformSignature("au PAY マーケット", hosts=(r"(^|\.)wowma\.jp$",)),
    PlatformSignature("メルカリShops", hosts=(r"(^|\.)mercari-shops\.com$",)),
    # ---- Japanese EC platforms --------------------------------------------------
    PlatformSignature(
        "MakeShop",
        hosts=(r"\.makeshop\.jp$",),
        html=(r"makeshop\.jp", r"/shop/shopdetail\.html", r"/shopdetail/\d{6,}", r"gigaplus\.makeshop", r"makeshop-multi-images", r"/makeshop/"),
        url=(r"/shopdetail/\d+",),
    ),
    PlatformSignature(
        "EC-CUBE",
        html=(r"ec-?cube", r"/html/template/[a-z0-9_]+/", r"/html/user_data/", r"/products/list\.php", r"eccube\.", r"/html/upload/save_image/"),
        cookies=(r"^eccube", r"^ECSESSID$"),
        headers=(r"x-powered-by: .*ec-?cube",),
    ),
    PlatformSignature(
        "BASE",
        hosts=(r"\.thebase\.in$", r"\.base\.shop$", r"\.base\.ec$", r"\.theshop\.jp$", r"\.buyshop\.jp$", r"\.official\.ec$", r"\.handcrafted\.jp$", r"\.shopselect\.net$", r"\.fashionstore\.jp$", r"\.supersale\.jp$", r"\.storeinfo\.jp$"),
        html=(r"basefile\.akamaized\.net", r"static\.thebase\.in", r"thebase\.in/", r"baseec-img-mng\.akamaized\.net", r"base-ec\d?\.akamaized\.net"),
    ),
    PlatformSignature(
        "STORES",
        hosts=(r"\.stores\.jp$", r"\.storeinfo\.jp$"),
        html=(r"stores\.jp/(?!help)", r"st\.stores\.jp", r"storesjp", r"img\.stores\.(jp|app)", r"assets\.stores\.app"),
    ),
    PlatformSignature(
        "カラーミーショップ",
        hosts=(r"\.shop-pro\.jp$", r"\.cart\.fc2\.com$"),
        html=(r"shop-pro\.jp", r"img\d+\.shop-pro\.jp", r"\bcolorme\b", r"cart-img\.shop-pro\.jp"),
    ),
    PlatformSignature(
        "futureshop",
        hosts=(r"\.future-shop\.jp$",),
        html=(r"future-?shop", r"/fs/[a-z0-9_-]+/(c|g)/", r"fs-client", r"\bFS2\b", r"/fs/[a-z0-9_-]+/GoodsSearchList\.html"),
        url=(r"/fs/[a-z0-9_-]+/",),
    ),
    PlatformSignature(
        "ショップサーブ",
        hosts=(r"\.shopserve\.jp$", r"\.estore\.jp$"),
        html=(r"shopserve", r"estore\.co\.jp", r"/SHOP/[A-Za-z0-9_-]+\.html"),
    ),
    PlatformSignature("ebisumart", hosts=(r"\.ebisumart\.com$",), html=(r"ebisumart",)),
    PlatformSignature("ecbeing", html=(r"ecbeing", r"/shop/g/g[A-Za-z0-9_-]+/", r"/shop/c/c[A-Za-z0-9_-]+/"), url=(r"/shop/g/g",)),
    PlatformSignature("ecforce", html=(r"ecforce", r"/shop/products/[a-z0-9_-]+\b.*ecforce"), cookies=(r"^_ec_force",)),
    PlatformSignature(
        "W2",
        html=(r"w2solution", r"w2[_-]?commerce", r"w2unified", r"/Form/Product/ProductDetail\.aspx", r"/Form/Product/ProductList\.aspx"),
        url=(r"/Form/Product/Product(Detail|List)\.aspx",),
    ),
    PlatformSignature("メルカート", html=(r"\bmercart\b",)),
    PlatformSignature("おちゃのこネット", hosts=(r"\.ocnk\.net$", r"\.ocnk\.me$"), html=(r"ocnk\.net", r"ocnk-?(static|img)", r"\bocnk\b")),
    PlatformSignature("イージーマイショップ", hosts=(r"\.easy-myshop\.jp$",), html=(r"easy-myshop\.jp", r"easymyshop")),
    PlatformSignature("らくうるカート", hosts=(r"\.raku-uru\.jp$",), html=(r"raku-uru\.jp", r"rakuuru")),
    PlatformSignature("Welcart", html=(r"\busces", r"\bwelcart\b", r"usc-e-shop")),
    PlatformSignature("Bカート", hosts=(r"\.bcart\.jp$",), html=(r"bcart\.jp", r"\bb-cart\b")),
    PlatformSignature("aiship", html=(r"\baiship\b", r"\bai-ship\b")),
    PlatformSignature("リピスト", html=(r"\brepist\b",)),
    PlatformSignature("サブスクストア", html=(r"subscription-store\.com", r"\bsubscstore\b")),
    PlatformSignature("コマース21", html=(r"commerce21", r"commerce-21", r"sweb_commerce21")),
    PlatformSignature("SI Web Shopping", html=(r"si ?web ?shopping", r"siwebshopping", r"/SIWebShopping/")),
    PlatformSignature("e-shopsカートS", hosts=(r"(^|\.)cart\d*\.e-shops\.jp$",), html=(r"e-shops\.jp", r"eshops-cart")),
)

_COMPILED = [
    (
        sig,
        [re.compile(p, re.I) for p in sig.hosts],
        [re.compile(p, re.I) for p in sig.html],
        [re.compile(p, re.I) for p in sig.headers],
        [re.compile(p, re.I) for p in sig.cookies],
        [re.compile(p, re.I) for p in sig.url],
    )
    for sig in SIGNATURES
]

ALL_PLATFORM_NAMES = [s.name for s in SIGNATURES]

# Products built on another platform's engine expose the parent's fingerprint. When a source
# that is authoritative for the child product (e.g. メルカート's own showcase) lists a store
# and detection finds the parent, the child product name is used.
PLATFORM_PARENTS: dict[str, str] = {"メルカート": "ecbeing"}


WEAK_CONFIDENCE = 0.65


def resolve_platform(detected: str | None, source_hint: str | None, confidence: float = 1.0) -> str | None:
    """Combine fingerprint detection with what the source itself states.

    * a child product listed by its own vendor wins over the parent engine's fingerprint
    * an authoritative source hint (vendor showcase, platform subdomain, marketplace API)
      wins over a single weak HTML match
    """
    if detected and source_hint and PLATFORM_PARENTS.get(source_hint) == detected:
        return source_hint
    if detected and source_hint and detected != source_hint and confidence < WEAK_CONFIDENCE:
        return source_hint
    return detected or source_hint

# Score threshold: one strong HTML hit (0.5) is enough when it is the only candidate;
# host matches are decisive.
THRESHOLD = 0.5


def detect_platform(
    url: str,
    html: str = "",
    headers: dict | None = None,
    cookies: list[str] | None = None,
) -> Detection:
    from urllib.parse import urlsplit

    host = (urlsplit(url).hostname or "").lower()
    header_lines = [f"{k.lower()}: {v}" for k, v in (headers or {}).items()]
    # Only look at the head + a bounded portion of the body for speed.
    sample = html[:600_000] if html else ""

    best = Detection(platform=None)
    for sig, hosts, htmls, hdrs, cks, urls in _COMPILED:
        score = 0.0
        evidence: list[str] = []
        for rx in hosts:
            if rx.search(host):
                score += 1.0
                evidence.append(f"host:{host}")
                break
        for rx in urls:
            if rx.search(url):
                score += 0.4
                evidence.append(f"url:{rx.pattern}")
                break
        html_hits = 0
        for rx in htmls:
            if sample and rx.search(sample):
                html_hits += 1
                evidence.append(f"html:{rx.pattern}")
        if html_hits:
            score += min(0.5 + 0.15 * (html_hits - 1), 0.9)
        for rx in hdrs:
            if any(rx.search(line) for line in header_lines):
                score += 0.6
                evidence.append(f"header:{rx.pattern}")
        for rx in cks:
            if any(rx.search(c) for c in (cookies or [])):
                score += 0.6
                evidence.append(f"cookie:{rx.pattern}")
        if score > best.confidence:
            best = Detection(platform=sig.name, confidence=min(score, 1.0), evidence=evidence)

    if best.confidence < THRESHOLD:
        return Detection(platform=None, confidence=best.confidence, evidence=best.evidence)
    return best
