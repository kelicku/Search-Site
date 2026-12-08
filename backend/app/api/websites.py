import csv
import io
from datetime import timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_admin
from app.db import SessionLocal, get_db
from app.i18n import name, request_lang, tr
from app.models import ContactStatus, DiscoveredWebsite, DiscoverySource
from app.schemas import WebsiteOut, WebsitePage

router = APIRouter(prefix="/api/websites", tags=["websites"])
JST = ZoneInfo("Asia/Tokyo")

STATUS_LABELS = {
    "active": "稼働中",
    "unreachable": "接続不可",
    "robots_blocked": "robots.txtで拒否",
    "not_ec": "EC未検出",
}
CONTACT_LABELS = {
    ContactStatus.PENDING: "連絡先取得待ち",
    ContactStatus.EMAIL_FOUND: "メール取得済み",
    ContactStatus.FORM_ONLY: "フォームのみ",
    ContactStatus.PAGE_ONLY: "連絡先ページのみ",
    ContactStatus.NOT_FOUND: "連絡先なし",
    ContactStatus.BLOCKED: "アクセス制限",
    ContactStatus.ERROR: "取得エラー",
}


class Filters:
    def __init__(
        self,
        q: str | None = Query(None, max_length=200, description="店舗名・URLで検索"),
        platform: str | None = Query(None, description="プラットフォーム（__none__ で未判定）"),
        source_id: int | None = None,
        has_email: bool | None = None,
        has_contact: bool | None = None,
        status: str | None = None,
        contact_status: str | None = None,
        job_id: int | None = None,
        sort: str = Query("discovery_date_desc", pattern="^(discovery_date_desc|discovery_date_asc|store_name_asc)$"),
    ):
        self.q, self.platform, self.source_id = q, platform, source_id
        self.has_email, self.has_contact, self.status = has_email, has_contact, status
        self.contact_status, self.job_id, self.sort = contact_status, job_id, sort

    def apply(self, stmt: Select) -> Select:
        W = DiscoveredWebsite
        if self.q:
            term = self.q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{term}%"
            stmt = stmt.where(or_(W.store_name.ilike(like, escape="\\"), W.website_url.ilike(like, escape="\\")))
        if self.platform == "__none__":
            stmt = stmt.where(W.detected_platform.is_(None))
        elif self.platform:
            stmt = stmt.where(W.detected_platform == self.platform)
        if self.source_id:
            stmt = stmt.where(W.discovery_source_id == self.source_id)
        if self.has_email is True:
            stmt = stmt.where(W.email_address.is_not(None))
        elif self.has_email is False:
            stmt = stmt.where(W.email_address.is_(None))
        if self.has_contact is True:
            stmt = stmt.where(W.contact_page_url.is_not(None))
        elif self.has_contact is False:
            stmt = stmt.where(W.contact_page_url.is_(None))
        if self.status:
            stmt = stmt.where(W.status == self.status)
        if self.contact_status:
            stmt = stmt.where(W.contact_status == self.contact_status)
        if self.job_id:
            stmt = stmt.where(W.discovery_job_id == self.job_id)
        return stmt

    def order(self, stmt: Select) -> Select:
        W = DiscoveredWebsite
        if self.sort == "discovery_date_asc":
            return stmt.order_by(W.discovery_date.asc(), W.id.asc())
        if self.sort == "store_name_asc":
            return stmt.order_by(W.store_name.asc(), W.id.asc())
        return stmt.order_by(W.discovery_date.desc(), W.id.desc())


def to_out(w: DiscoveredWebsite, lang: str = "ja") -> WebsiteOut:
    out = WebsiteOut.model_validate(w)
    out.discovery_source_name = w.source.source_name if w.source else None
    out.error_message = tr(out.error_message, lang)
    return out


@router.get("", response_model=WebsitePage)
def list_websites(
    f: Filters = Depends(),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    lang: str = Depends(request_lang),
):
    base = f.apply(select(DiscoveredWebsite))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(f.order(base).options(joinedload(DiscoveredWebsite.source)).offset((page - 1) * page_size).limit(page_size))
    return WebsitePage(items=[to_out(w, lang) for w in rows], total=total, page=page, page_size=page_size)


@router.get("/facets")
def facets(db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    W = DiscoveredWebsite
    platforms = db.execute(select(W.detected_platform, func.count()).group_by(W.detected_platform).order_by(func.count().desc())).all()
    sources = db.execute(
        select(DiscoverySource.id, DiscoverySource.source_name, func.count(W.id))
        .join(W, W.discovery_source_id == DiscoverySource.id)
        .group_by(DiscoverySource.id, DiscoverySource.source_name)
        .order_by(DiscoverySource.sort_order)
    ).all()
    stats = db.execute(
        select(
            func.count(W.id),
            func.count(W.email_address),
            func.count(W.contact_page_url),
        )
    ).one()
    return {
        "platforms": [{"name": p, "count": c} for p, c in platforms],
        "sources": [{"id": i, "name": n, "count": c} for i, n, c in sources],
        "totals": {"websites": stats[0], "with_email": stats[1], "with_contact_page": stats[2]},
        "status_labels": {k: tr(v, lang) for k, v in STATUS_LABELS.items()},
        "contact_labels": {k: tr(v, lang) for k, v in CONTACT_LABELS.items()},
    }


@router.get("/copy-list")
def copy_list(
    field: str = Query(..., pattern="^(url|email)$"),
    f: Filters = Depends(),
    db: Session = Depends(get_db),
):
    """Every website URL (or every published email address found) matching the filters, for copying."""
    W = DiscoveredWebsite
    if field == "url":
        items = list(db.scalars(f.order(f.apply(select(W.website_url)))))
    else:
        stmt = f.order(f.apply(select(W.email_address).where(W.email_address.is_not(None))))
        seen: set[str] = set()
        items = []
        for e in db.scalars(stmt):
            k = e.strip().lower()
            if k and k not in seen:
                seen.add(k)
                items.append(e.strip())
    return {"field": field, "count": len(items), "items": items}


def _csv_safe(v) -> str:
    """Prevent CSV/Excel formula injection."""
    s = "" if v is None else str(v)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@router.get("/export.csv")
def export_csv(f: Filters = Depends(), lang: str = Depends(request_lang)):
    stmt = f.order(f.apply(select(DiscoveredWebsite)))

    def gen():
        # Own session: request-scoped dependencies are closed before a streaming body runs.
        with SessionLocal() as db:
            source_names = dict(db.execute(select(DiscoverySource.id, DiscoverySource.source_name)).all())
            buf = io.StringIO()
            writer = csv.writer(buf)
            buf.write("\ufeff")  # BOM so Excel opens Japanese text correctly
            writer.writerow(["No."] + [tr(h, lang) for h in (
                "店舗名", "ウェブサイトURL", "プラットフォーム", "取得元", "お問い合わせページ", "メールアドレス",
                "メール掲載ページ", "問い合わせフォーム", "取得日", "ステータス", "連絡先ステータス")])
            yes, undetected = tr("あり", lang), tr("未判定", lang)
            n = 0
            for w in db.scalars(stmt.execution_options(yield_per=500)):
                n += 1
                d = w.discovery_date if w.discovery_date.tzinfo else w.discovery_date.replace(tzinfo=timezone.utc)
                writer.writerow([n, _csv_safe(w.store_name), _csv_safe(w.website_url),
                                 _csv_safe(name(w.detected_platform, lang) or undetected),
                                 _csv_safe(name(source_names.get(w.discovery_source_id, ""), lang)), _csv_safe(w.contact_page_url),
                                 _csv_safe(w.email_address), _csv_safe(w.email_source_url), yes if w.has_contact_form else "",
                                 d.astimezone(JST).strftime("%Y-%m-%d %H:%M"), tr(STATUS_LABELS.get(w.status, w.status), lang),
                                 tr(CONTACT_LABELS.get(w.contact_status, w.contact_status), lang)])
                if buf.tell() > 65536:
                    yield buf.getvalue()
                    buf.seek(0)
                    buf.truncate()
            yield buf.getvalue()

    return StreamingResponse(
        gen(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=\"discovered_websites.csv\""},
    )


@router.post("/{website_id}/recheck", response_model=WebsiteOut)
def recheck_contacts(website_id: int, db: Session = Depends(get_db), lang: str = Depends(request_lang)):
    w = db.get(DiscoveredWebsite, website_id)
    if not w:
        raise HTTPException(404, "ウェブサイトが見つかりません。")
    from app.tasks import submit_contacts

    w.contact_status = ContactStatus.PENDING
    db.commit()
    submit_contacts(w.id)
    db.refresh(w)
    return to_out(w, lang)


@router.delete("/{website_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_website(website_id: int, db: Session = Depends(get_db)):
    w = db.get(DiscoveredWebsite, website_id)
    if not w:
        raise HTTPException(404, "ウェブサイトが見つかりません。")
    db.delete(w)
    db.commit()
