"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type WebsiteFilters } from "@/lib/api";
import { CONTACT_STATUS, WEBSITE_STATUS, fmtDate } from "@/lib/labels";
import type { Facets, Source, WebsitePage } from "@/lib/types";
import { Badge } from "./Badge";
import { useToast } from "./Toast";
import { useI18n } from "@/lib/i18n";
import { CopyButtons } from "./CopyButtons";

interface Props {
  sources: Source[];
  refreshKey: number;
  initialFilters?: WebsiteFilters;
}

const PAGE_SIZES = [25, 50, 100, 200];

function ExtLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="link break-all" title={href}>
      {children}
    </a>
  );
}

function shortUrl(u: string) {
  try {
    const p = new URL(u);
    const s = p.host + (p.pathname === "/" ? "" : p.pathname);
    return s.length > 48 ? s.slice(0, 46) + "…" : s;
  } catch {
    return u;
  }
}

export function ResultsSection({ sources, refreshKey, initialFilters }: Props) {
  const toast = useToast();
  const { t, dn } = useI18n();
  const [filters, setFilters] = useState<WebsiteFilters>({ sort: "discovery_date_desc", ...initialFilters });
  const [qInput, setQInput] = useState(initialFilters?.q || "");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [data, setData] = useState<WebsitePage | null>(null);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [d, f] = await Promise.all([api.websites(filters, page, pageSize), api.facets()]);
      setData(d);
      setFacets(f);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("結果を読み込めませんでした。"));
    } finally {
      setLoading(false);
    }
  }, [filters, page, pageSize, t]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  // Debounced store-name search.
  useEffect(() => {
    const t = setTimeout(() => {
      setFilters((f) => (f.q === qInput ? f : { ...f, q: qInput }));
      setPage(1);
    }, 350);
    return () => clearTimeout(t);
  }, [qInput]);

  function setFilter<K extends keyof WebsiteFilters>(k: K, v: WebsiteFilters[K]) {
    setFilters((f) => ({ ...f, [k]: v }));
    setPage(1);
  }

  async function recheck(id: number) {
    try {
      await api.recheck(id);
      toast(t("連絡先の再取得を開始しました。"), "info");
      setTimeout(load, 1500);
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("再取得できませんでした。"), "error");
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const offset = data ? (data.page - 1) * data.page_size : 0;
  const hasFilters = !!(filters.q || filters.platform || filters.source_id || filters.has_email || filters.has_contact || filters.status || filters.job_id);

  return (
    <section className="card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div>
          <h2 className="text-base font-bold">{t("検索結果")}</h2>
          {facets && (
            <p className="text-xs text-slate-500">
              {t("登録サイト {a} 件 ・ メールあり {b} 件 ・ 連絡先ページあり {c} 件", {
                a: facets.totals.websites.toLocaleString(),
                b: facets.totals.with_email.toLocaleString(),
                c: facets.totals.with_contact_page.toLocaleString(),
              })}
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <CopyButtons filters={filters} />
          <button className="btn-secondary" onClick={load} disabled={loading}>
            {loading ? t("更新中…") : t("更新")}
          </button>
          <a className="btn-primary" href={api.exportUrl(filters)} download>
            {t("CSVエクスポート")}
          </a>
        </div>
      </div>

      {/* --- filters --- */}
      <div className="grid gap-3 border-b border-slate-200 bg-slate-50/60 px-5 py-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2">
          <label className="label" htmlFor="q">
            {t("店舗名で検索")}
          </label>
          <input id="q" className="input" placeholder={t("店舗名・URLの一部")} value={qInput} onChange={(e) => setQInput(e.target.value)} />
        </div>
        <div>
          <label className="label">{t("プラットフォーム")}</label>
          <select className="input" value={filters.platform || ""} onChange={(e) => setFilter("platform", e.target.value)}>
            <option value="">{t("すべて")}</option>
            {facets?.platforms.map((p) => (
              <option key={p.name ?? "__none__"} value={p.name ?? "__none__"}>
                {p.name ? dn(p.name) : t("未判定")}{t("（{x}）", { x: p.count })}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">{t("取得元")}</label>
          <select className="input" value={filters.source_id || ""} onChange={(e) => setFilter("source_id", e.target.value)}>
            <option value="">{t("すべて")}</option>
            {sources.map((s) => {
              const c = facets?.sources.find((x) => x.id === s.id)?.count;
              return (
                <option key={s.id} value={s.id}>
                  {dn(s.source_name)}
                  {c ? t("（{x}）", { x: c }) : ""}
                </option>
              );
            })}
          </select>
        </div>
        <div>
          <label className="label">{t("メールアドレス")}</label>
          <select className="input" value={filters.has_email || ""} onChange={(e) => setFilter("has_email", e.target.value)}>
            <option value="">{t("すべて")}</option>
            <option value="true">{t("あり")}</option>
            <option value="false">{t("なし")}</option>
          </select>
        </div>
        <div>
          <label className="label">{t("お問い合わせページ")}</label>
          <select className="input" value={filters.has_contact || ""} onChange={(e) => setFilter("has_contact", e.target.value)}>
            <option value="">{t("すべて")}</option>
            <option value="true">{t("あり")}</option>
            <option value="false">{t("なし")}</option>
          </select>
        </div>
        <div>
          <label className="label">{t("ステータス")}</label>
          <select className="input" value={filters.status || ""} onChange={(e) => setFilter("status", e.target.value)}>
            <option value="">{t("すべて")}</option>
            {Object.entries(WEBSITE_STATUS).map(([k, v]) => (
              <option key={k} value={k}>
                {t(v.label)}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">{t("並び順")}</label>
          <select className="input" value={filters.sort} onChange={(e) => setFilter("sort", e.target.value)}>
            <option value="discovery_date_desc">{t("取得日（新しい順）")}</option>
            <option value="discovery_date_asc">{t("取得日（古い順）")}</option>
            <option value="store_name_asc">{t("店舗名（昇順）")}</option>
          </select>
        </div>
        <div className="flex items-end gap-2 lg:col-span-3">
          {filters.job_id && (
            <span className="badge bg-brand-50 text-brand-700 ring-brand-100">
              {t("ジョブ #{id} の結果", { id: filters.job_id })}
              <button className="ml-1 font-bold" onClick={() => setFilter("job_id", "")} aria-label={t("解除")}>
                ×
              </button>
            </span>
          )}
          {hasFilters && (
            <button
              className="text-xs text-slate-500 hover:text-slate-800 hover:underline"
              onClick={() => {
                setQInput("");
                setFilters({ sort: filters.sort });
                setPage(1);
              }}
            >
              {t("条件をクリア")}
            </button>
          )}
        </div>
      </div>

      {error && <div className="m-5 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      {/* --- table --- */}
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
            <tr>
              <th className="px-3 py-2.5 text-right">No.</th>
              <th className="px-3 py-2.5">{t("店舗名")}</th>
              <th className="px-3 py-2.5">{t("ウェブサイトURL")}</th>
              <th className="px-3 py-2.5">{t("プラットフォーム")}</th>
              <th className="px-3 py-2.5">{t("取得元")}</th>
              <th className="px-3 py-2.5">{t("お問い合わせページ")}</th>
              <th className="px-3 py-2.5">{t("メールアドレス")}</th>
              <th className="px-3 py-2.5">{t("取得日")}</th>
              <th className="px-3 py-2.5">{t("ステータス")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data?.items.map((w, i) => {
              const st = WEBSITE_STATUS[w.status] || { label: w.status, cls: "" };
              const cs = CONTACT_STATUS[w.contact_status] || { label: w.contact_status, cls: "" };
              return (
                <tr key={w.id} className="align-top hover:bg-slate-50/70">
                  <td className="px-3 py-2.5 text-right tabular-nums text-slate-500">{offset + i + 1}</td>
                  <td className="max-w-[220px] px-3 py-2.5 font-medium">{w.store_name || "—"}</td>
                  <td className="px-3 py-2.5">
                    <ExtLink href={w.website_url}>{shortUrl(w.website_url)}</ExtLink>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5" title={w.platform_evidence || undefined}>
                    {w.detected_platform ? dn(w.detected_platform) : <span className="text-slate-400">{t("未判定")}</span>}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-slate-600">{w.discovery_source_name ? dn(w.discovery_source_name) : "—"}</td>
                  <td className="px-3 py-2.5">
                    {w.contact_page_url ? (
                      <ExtLink href={w.contact_page_url}>{w.has_contact_form ? t("フォーム") : t("ページを開く")}</ExtLink>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    {w.email_address ? (
                      <span className="break-all" title={w.email_source_url ? t("掲載ページ: {url}", { url: w.email_source_url }) : undefined}>
                        {w.email_address}
                      </span>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 tabular-nums text-slate-600">{fmtDate(w.discovery_date)}</td>
                  <td className="px-3 py-2.5">
                    <div className="flex flex-col items-start gap-1">
                      <Badge label={t(st.label)} cls={st.cls} title={w.error_message || undefined} />
                      <Badge label={t(cs.label)} cls={cs.cls} />
                      {w.status !== "unreachable" && w.contact_status !== "pending" && (
                        <button className="text-[11px] text-slate-400 hover:text-brand-600" onClick={() => recheck(w.id)}>
                          {t("再取得")}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
            {data && data.items.length === 0 && (
              <tr>
                <td colSpan={9} className="px-3 py-12 text-center text-sm text-slate-500">
                  {hasFilters ? t("条件に一致するウェブサイトはありません。") : t("まだウェブサイトがありません。検索元を選択して「検索開始」を押してください。")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* --- pagination --- */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-5 py-3 text-sm">
        <div className="text-slate-600">
          {data ? t("{total} 件中 {from}–{to} 件を表示", { total: data.total.toLocaleString(), from: data.total ? offset + 1 : 0, to: offset + data.items.length }) : t("読み込み中…")}
        </div>
        <div className="flex items-center gap-2">
          <select
            className="input w-auto py-1"
            value={pageSize}
            onChange={(e) => {
              setPageSize(Number(e.target.value));
              setPage(1);
            }}
            aria-label={t("表示件数")}
          >
            {PAGE_SIZES.map((n) => (
              <option key={n} value={n}>
                {t("{n} 件", { n })}
              </option>
            ))}
          </select>
          <button className="btn-secondary px-3 py-1" onClick={() => setPage(1)} disabled={page <= 1}>
            «
          </button>
          <button className="btn-secondary px-3 py-1" onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page <= 1}>
            {t("前へ")}
          </button>
          <span className="tabular-nums text-slate-600">
            {page} / {totalPages}
          </span>
          <button className="btn-secondary px-3 py-1" onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page >= totalPages}>
            {t("次へ")}
          </button>
          <button className="btn-secondary px-3 py-1" onClick={() => setPage(totalPages)} disabled={page >= totalPages}>
            »
          </button>
        </div>
      </div>
    </section>
  );
}
