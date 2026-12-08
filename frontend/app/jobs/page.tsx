"use client";

import Link from "next/link";
import { Fragment, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { JOB_STATUS, fmtDate } from "@/lib/labels";
import type { Facets, Job } from "@/lib/types";
import { Badge } from "@/components/Badge";
import { CopyButtons } from "@/components/CopyButtons";
import { useI18n } from "@/lib/i18n";

const PAGE = 50;

export default function JobsPage() {
  const { t, dn } = useI18n();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<Job | null>(null);
  const [shown, setShown] = useState(PAGE);
  const [facets, setFacets] = useState<Facets | null>(null);
  const shownRef = useRef(PAGE);
  shownRef.current = shown;

  async function load() {
    try {
      // one extra row tells whether older searches exist
      const [list, f] = await Promise.all([api.jobs(shownRef.current + 1), api.facets()]);
      setJobs(list);
      setFacets(f);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("検索履歴を読み込めませんでした。"));
    }
  }

  useEffect(() => {
    load();
  }, [shown]);

  useEffect(() => {
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);

  const visible = (jobs || []).slice(0, shown);
  const hasMore = (jobs || []).length > shown;

  async function toggle(j: Job) {
    if (open?.id === j.id) return setOpen(null);
    try {
      setOpen(await api.job(j.id));
    } catch {
      setOpen(null);
    }
  }

  const failedSources = (jobs || []).filter((j) => j.status === "failed");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-bold">{t("検索履歴")}</h1>
        <p className="text-sm text-slate-500">{t("実行した検索ジョブと、その結果・エラーを確認できます。行をクリックすると詳細ログを表示します。")}</p>
      </div>
      {facets && (
        <div className="card flex flex-wrap items-center justify-between gap-3 p-4">
          <div>
            <h2 className="text-sm font-bold text-slate-700">{t("これまでに見つかったすべてのサイト")}</h2>
            <p className="text-sm text-slate-600">
              {t("登録サイト {a} 件 ・ メールあり {b} 件 ・ 連絡先ページあり {c} 件", {
                a: facets.totals.websites.toLocaleString(),
                b: facets.totals.with_email.toLocaleString(),
                c: facets.totals.with_contact_page.toLocaleString(),
              })}
            </p>
            <p className="text-xs text-slate-500">{t("ここにあるサイトは次の検索では除外されます。")}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <CopyButtons filters={{}} />
            <Link className="btn-primary" href="/">
              {t("一覧を表示")}
            </Link>
          </div>
        </div>
      )}
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}
      {failedSources.length > 0 && (
        <div className="card border-amber-200 p-4">
          <h2 className="mb-2 text-sm font-bold text-amber-800">{t("取得に失敗したソース（直近）")}</h2>
          <ul className="space-y-1 text-sm text-amber-900">
            {failedSources.slice(0, 5).map((j) => (
              <li key={j.id}>
                <span className="font-semibold">{dn(j.source_name)}</span>{t("（{x}）", { x: `#${j.id} · ${fmtDate(j.completed_at)}` })}: {j.error_message}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="card overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
            <tr>
              <th className="px-3 py-2.5">ID</th>
              <th className="px-3 py-2.5">{t("検索元")}</th>
              <th className="px-3 py-2.5">{t("開始")}</th>
              <th className="px-3 py-2.5">{t("終了")}</th>
              <th className="px-3 py-2.5">{t("ステータス")}</th>
              <th className="px-3 py-2.5 text-right">{t("候補")}</th>
              <th className="px-3 py-2.5 text-right">{t("新規")}</th>
              <th className="px-3 py-2.5 text-right">{t("重複")}</th>
              <th className="px-3 py-2.5 text-right">{t("対象外")}</th>
              <th className="px-3 py-2.5 text-right">{t("失敗")}</th>
              <th className="px-3 py-2.5 text-right">{t("連絡先")}</th>
              <th className="px-3 py-2.5">{t("メッセージ")}</th>
              <th className="px-3 py-2.5"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {visible.map((j) => (
              <Fragment key={j.id}>
                <tr className="cursor-pointer hover:bg-slate-50" onClick={() => toggle(j)}>
                  <td className="px-3 py-2.5 tabular-nums">#{j.id}</td>
                  <td className="whitespace-nowrap px-3 py-2.5 font-medium">{j.source_name ? dn(j.source_name) : t("（削除済み）")}</td>
                  <td className="whitespace-nowrap px-3 py-2.5 tabular-nums">{fmtDate(j.started_at || j.created_at)}</td>
                  <td className="whitespace-nowrap px-3 py-2.5 tabular-nums">{fmtDate(j.completed_at)}</td>
                  <td className="px-3 py-2.5">
                    <Badge {...JOB_STATUS[j.status]} label={t(JOB_STATUS[j.status].label)} />
                  </td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{j.total_discovered}</td>
                  <td className="px-3 py-2.5 text-right font-semibold tabular-nums">{j.total_new}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{j.total_duplicates}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{j.total_filtered + j.total_invalid}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{j.total_failed}</td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums">
                    {j.contacts_done}/{j.contacts_total}
                  </td>
                  <td className="min-w-[220px] max-w-[380px] px-3 py-2.5 text-slate-600">{j.message}</td>
                  <td className="whitespace-nowrap px-3 py-2.5">
                    {j.total_new > 0 && (
                      <div className="flex flex-col items-stretch gap-1 text-center">
                        <Link className="link text-xs" href={`/?job_id=${j.id}`} onClick={(e) => e.stopPropagation()}>
                          {t("結果を見る")}
                        </Link>
                        <CopyButtons filters={{ job_id: String(j.id) }} small />
                      </div>
                    )}
                  </td>
                </tr>
                {open?.id === j.id && (
                  <tr>
                    <td colSpan={13} className="bg-slate-50 px-3 py-3">
                      <ol className="max-h-72 space-y-0.5 overflow-auto rounded-md bg-slate-900 p-3 font-mono text-xs text-slate-100">
                        {open.events.map((e, i) => (
                          <li key={i} className={e.level === "error" ? "text-red-300" : e.level === "warning" ? "text-amber-300" : ""}>
                            {fmtDate(e.t)} [{e.level}] {e.msg}
                          </li>
                        ))}
                        {open.events.length === 0 && <li>{t("ログはありません。")}</li>}
                      </ol>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
            {jobs && jobs.length === 0 && (
              <tr>
                <td colSpan={13} className="px-3 py-12 text-center text-slate-500">
                  {t("まだ検索は実行されていません。")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {hasMore && (
        <div className="text-center">
          <button className="btn-secondary" onClick={() => setShown((n) => n + PAGE)}>
            {t("さらに古い検索を表示")}
          </button>
        </div>
      )}
    </div>
  );
}
