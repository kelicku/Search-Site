"""Public contact-information extraction.

Rules (by design):
* Only addresses literally published on the store's own public pages are recorded
  (mailto: links and plain text). Addresses are NEVER generated from the domain name.
* Deliberately obfuscated addresses ("info[at]example.jp", Cloudflare email protection,
  images) are treated as the owner's wish not to be harvested and are not decoded.
* robots.txt, rate limits and access restrictions are respected by PoliteFetcher; pages that
  need a login or show a CAPTCHA are simply not processed.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

from app.config import get_settings
from app.db import SessionLocal
from app.http.fetcher import PoliteFetcher
from app.models import ContactStatus, DiscoveredWebsite
from app.urls import normalize_url, normalized_domain, same_site

log = logging.getLogger(__name__)

# (keyword, weight, kind). kind: "contact" = inquiry page, "legal" = 特商法/会社概要
LINK_KEYWORDS: list[tuple[str, int, str]] = [
    ("特定商取引法", 10, "legal"),
    ("特定商取引", 10, "legal"),
    ("特商法", 9, "legal"),
    ("通信販売法", 8, "legal"),
    ("お問い合わせ", 9, "contact"),
    ("お問合せ", 9, "contact"),
    ("お問合わせ", 9, "contact"),
    ("問い合わせ", 8, "contact"),
    ("問合せ", 8, "contact"),
    ("会社概要", 7, "legal"),
    ("運営会社", 6, "legal"),
    ("ショップ情報", 6, "legal"),
    ("ショップについて", 5, "legal"),
    ("店舗情報", 5, "legal"),
    ("会社案内", 5, "legal"),
    ("contact us", 8, "contact"),
    ("contact", 7, "contact"),
    ("inquiry", 7, "contact"),
    ("company", 4, "legal"),
    ("about us", 3, "legal"),
]
HREF_PATTERNS: list[tuple[re.Pattern, int, str]] = [
    (re.compile(r"(tokutei|tokusho|tokushoho|law|legal|commercial|transaction)", re.I), 7, "legal"),
    (re.compile(r"(contact|inquiry|toiawase|otoiawase|enquiry)", re.I), 7, "contact"),
    (re.compile(r"(company|about|corporate|gaiyou|shopinfo|shop_info)", re.I), 3, "legal"),
    (re.compile(r"/info\.html$", re.I), 5, "legal"),  # 楽天市場 会社概要ページ
]

EMAIL_RE = re.compile(r"(?<![\w.+-])([a-zA-Z0-9][a-zA-Z0-9._%+-]{0,63}@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9-]{1,63})*\.[a-zA-Z]{2,24})(?![\w-])")
BAD_EMAIL_LOCALS = re.compile(r"^(example|sample|test|your|yourname|name|xxx+|abc|user|someone|email|mail|address)$", re.I)
BAD_EMAIL_DOMAINS = (
    "example.com", "example.jp", "example.co.jp", "domain.com", "sentry.io", "wixpress.com", "sentry-next.wixpress.com",
    "mysite.com", "xxx.com", "xxx.co.jp", "email.com",
)
# Support addresses of platform vendors appear in footers but are not the store's address.
VENDOR_EMAIL_DOMAINS = (
    "makeshop.jp", "makeshop.co.jp", "shop-pro.jp", "gmo.jp", "thebase.in", "thebase.com", "stores.jp", "stores.fun",
    "future-shop.jp", "shopserve.jp", "estore.co.jp", "ebisumart.com", "ecbeing.net", "ec-cube.net", "ocnk.net",
    "easy-myshop.jp", "raku-uru.jp", "bcart.jp", "aiship.jp", "rakuten.co.jp", "yahoo.co.jp", "mercari.com",
)
ASSET_SUFFIX = re.compile(r"\.(png|jpe?g|gif|webp|svg|css|js|ico|bmp|avif)$", re.I)


@dataclass
class ContactResult:
    status: str = ContactStatus.NOT_FOUND
    contact_page_url: str | None = None
    email: str | None = None
    email_source_url: str | None = None
    has_form: bool = False
    pages_checked: list[str] = field(default_factory=list)
    error: str | None = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _valid_email(email: str) -> bool:
    email = email.strip().strip(".").lower()
    if len(email) > 254 or email.count("@") != 1:
        return False
    local, domain = email.split("@")
    if BAD_EMAIL_LOCALS.match(local) or ASSET_SUFFIX.search(email):
        return False
    if re.search(r"@\d+x\.", email):  # logo@2x.png style
        return False
    if any(domain == d or domain.endswith("." + d) for d in BAD_EMAIL_DOMAINS):
        return False
    return True


def _is_vendor_email(email: str) -> bool:
    domain = email.split("@")[-1].lower()
    return any(domain == d or domain.endswith("." + d) for d in VENDOR_EMAIL_DOMAINS)


def extract_emails(html: str) -> list[str]:
    """Emails explicitly published on the page (mailto: + visible text), in page order."""
    soup = BeautifulSoup(html, "lxml")
    found: list[str] = []

    for a in soup.select("a[href^='mailto:' i], a[href^='MAILTO:']"):
        addr = unquote(a["href"].split(":", 1)[1].split("?")[0]).strip()
        for part in addr.split(","):
            part = unicodedata.normalize("NFKC", part).strip()
            if EMAIL_RE.fullmatch(part) and _valid_email(part):
                found.append(part.lower())

    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    # Cloudflare-protected / obfuscated emails are intentionally not decoded.
    for tag in soup.select("[data-cfemail], .__cf_email__"):
        tag.decompose()
    text = unicodedata.normalize("NFKC", soup.get_text(" "))
    for m in EMAIL_RE.finditer(text):
        e = m.group(1).strip(".")
        if _valid_email(e):
            found.append(e.lower())

    out, seen = [], set()
    for e in found:
        if e not in seen:
            seen.add(e)
            out.append(e)
    return out


def has_contact_form(html: str) -> bool:
    soup = BeautifulSoup(html, "lxml")
    for form in soup.find_all("form"):
        action = (form.get("action") or "").lower()
        if re.search(r"(search|login|cart|signin|newsletter)", action):
            continue
        if form.find("textarea") is not None:
            return True
        if form.find("input", attrs={"type": "email"}) is not None and form.find(["select", "textarea"]) is not None:
            return True
    # embedded form services
    return bool(re.search(r"(formrun\.com|form\.run|hubspot.*forms|docs\.google\.com/forms|formmailer|tayori\.com|ssl\.form-mailer\.jp|f\.msgs\.jp|form\.kintoneapp\.com)", html, re.I))


def rank_contact_links(html: str, base_url: str) -> list[tuple[int, str, str, str]]:
    """Return [(score, url, kind, text)] for same-site links that look like contact/legal pages."""
    soup = BeautifulSoup(html, "lxml")
    scored: dict[str, tuple[int, str, str]] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        url = normalize_url(href, base=base_url)
        if not url or not same_site(url, base_url):
            continue
        if url.rstrip("/") == base_url.rstrip("/"):
            continue
        text = unicodedata.normalize("NFKC", (a.get_text(" ", strip=True) or a.get("title") or "")).lower()
        img = a.find("img")
        if img is not None and img.get("alt"):
            text += " " + unicodedata.normalize("NFKC", img["alt"]).lower()
        score, kind = 0, ""
        for kw, w, k in LINK_KEYWORDS:
            if unicodedata.normalize("NFKC", kw).lower() in text and w > score:
                score, kind = w, k
        path = urlsplit(url).path + "?" + urlsplit(url).query
        for rx, w, k in HREF_PATTERNS:
            if rx.search(path):
                if w > score:
                    kind = k
                score += w // 2 if score else w
                break
        if score <= 0:
            continue
        prev = scored.get(url)
        if prev is None or score > prev[0]:
            scored[url] = (score, kind, text[:60])
    return sorted(((s, u, k, t) for u, (s, k, t) in scored.items()), key=lambda x: -x[0])


def find_contacts(fetcher: PoliteFetcher, website_url: str, max_pages: int | None = None) -> ContactResult:
    max_pages = max_pages or get_settings().contact_max_pages
    result = ContactResult()
    home = fetcher.get(website_url)
    if home.blocked_by_robots:
        result.status = ContactStatus.BLOCKED
        result.error = "robots.txt によりアクセスが許可されていません。"
        return result
    if not home.ok or not home.is_html:
        result.status = ContactStatus.ERROR
        result.error = home.error or "HTML以外の応答"
        return result
    base = home.final_url or website_url
    result.pages_checked.append(base)
    site_domain = normalized_domain(base)

    emails: list[tuple[str, str, int]] = []  # (email, page_url, priority)

    def collect(html: str, page_url: str, priority: int) -> None:
        for e in extract_emails(html):
            if not _is_vendor_email(e):
                emails.append((e, page_url, priority))

    collect(home.text, base, 1)
    links = rank_contact_links(home.text, base)
    contact_page: str | None = None
    legal_page: str | None = None
    form_page: str | None = None

    for score, url, kind, _text in links[:max_pages]:
        res = fetcher.get(url)
        if not res.ok or not res.is_html:
            continue
        result.pages_checked.append(url)
        priority = 3 if kind == "legal" else 2
        collect(res.text, res.final_url or url, priority)
        if kind == "contact" and contact_page is None:
            contact_page = res.final_url or url
        if kind == "legal" and legal_page is None:
            legal_page = res.final_url or url
        if form_page is None and has_contact_form(res.text):
            form_page = res.final_url or url
        # 2nd hop: a 会社概要 page sometimes links the 特商法 / contact page
        if len(result.pages_checked) < max_pages + 1 and kind == "legal" and not emails:
            for s2, u2, k2, _ in rank_contact_links(res.text, base)[:2]:
                if u2 in result.pages_checked or s2 < 7:
                    continue
                r2 = fetcher.get(u2)
                if r2.ok and r2.is_html:
                    result.pages_checked.append(u2)
                    collect(r2.text, r2.final_url or u2, 3 if k2 == "legal" else 2)
                    if k2 == "contact" and contact_page is None:
                        contact_page = r2.final_url or u2
                    if form_page is None and has_contact_form(r2.text):
                        form_page = r2.final_url or u2
                break
        if emails and contact_page and legal_page:
            break

    if form_page is None and has_contact_form(home.text):
        form_page = base

    result.has_form = form_page is not None
    result.contact_page_url = contact_page or form_page or legal_page

    if emails:
        def rank(e: tuple[str, str, int]) -> tuple[int, int]:
            own = 1 if e[0].split("@")[1].endswith(site_domain) or site_domain.endswith(e[0].split("@")[1]) else 0
            return (own, e[2])

        best = max(emails, key=rank)
        result.email, result.email_source_url = best[0], best[1]
        result.status = ContactStatus.EMAIL_FOUND
    elif result.has_form:
        result.status = ContactStatus.FORM_ONLY
    elif result.contact_page_url:
        result.status = ContactStatus.PAGE_ONLY
    else:
        result.status = ContactStatus.NOT_FOUND
    return result


def extract_contacts_for_website(website_id: int, fetcher: PoliteFetcher | None = None) -> str | None:
    db = SessionLocal()
    try:
        w = db.get(DiscoveredWebsite, website_id)
        if w is None:
            return None
        fetcher = fetcher or PoliteFetcher()
        try:
            r = find_contacts(fetcher, w.website_url)
        except Exception as exc:  # pragma: no cover
            log.exception("contact extraction failed for %s", w.website_url)
            r = ContactResult(status=ContactStatus.ERROR, error=exc.__class__.__name__)
        w.contact_status = r.status
        w.contact_page_url = r.contact_page_url
        w.email_address = r.email
        w.email_source_url = r.email_source_url
        w.has_contact_form = r.has_form
        w.contact_checked_at = utcnow()
        w.last_checked_at = utcnow()
        if r.error:
            w.error_message = r.error
        db.commit()
        return r.status
    finally:
        db.close()
