"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { CATEGORY_LABELS, JOB_STATUS, SOURCE_LAST_STATUS, fmtDate } from "@/lib/labels";
import type { Job, Meta, Source } from "@/lib/types";
import { useToast } from "./Toast";
import { useI18n } from "@/lib/i18n";
import { Badge } from "./Badge";
import { CopyButtons } from "./CopyButtons";
import Link from "next/link";

const CATEGORY_ORDER = ["ec_platform", "marketplace", "directory"] as const;
const ACTIVE = new Set(["queued", "running", "cancelling"]);

interface Props {
  sources: Source[];
  meta: Meta | null;
  onJobUpdate: (job: Job) => void;
}

export function SearchPanel({ sources, meta, onJobUpdate }: Props) {
  const toast = useToast();
  const { t, dn } = useI18n();
  const [sourceId, setSourceId] = useState<number | "">("");
  const [maxCandidates, setMaxCandidates] = useState<string>("");
  const [job, setJob] = useState<Job | null>(null);
  const [starting, setStarting] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [showLog, setShowLog] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const announced = useRef<Set<string>>(new Set());

  const source = useMemo(() => sources.find((s) => s.id === sourceId) || null, [sources, sourceId]);
  const grouped = useMemo(
    () => CATEGORY_ORDER.map((c) => ({ cat: c, items: sources.filter((s) => s.source_category === c) })).filter((g) => g.items.length),
    [sources],
  );
  const importOnly = !!source && source.methods.length > 0 && source.methods.every((m) => m === "csv_import");
  const canImport = !!source && source.methods.includes("csv_import");
  const unavailable = !!source && source.availability.length > 0 && !importOnly;
  const running = !!job && ACTIVE.has(job.status);
  const contactsRunning = !!job && job.status === "completed" && job.contacts_done < job.contacts_total;

  // After a page reload, resume tracking a job that is still running.
  useEffect(() => {
    api
      .jobs(10)
      .then(async (list) => {
        const active = list.find((j) => ACTIVE.has(j.status));
        if (!active) return;
        announced.current.add(`${active.id}:running`);
        const full = await api.job(active.id);
        setJob(full);
        if (full.source_id) setSourceId(full.source_id);
      })
      .catch(() => {});
  }, []);

  // Poll the active job.
  useEffect(() => {
    if (!job || (!running && !contactsRunning)) return;
    const t = setInterval(async () => {
      try {
        const j = await api.job(job.id);
        setJob(j);
        onJobUpdate(j);
      } catch {
        /* transient */
      }
    }, 2500);
    return () => clearInterval(t);
  }, [job, running, contactsRunning, onJobUpdate]);

  // Announce state transitions once.
  useEffect(() => {
    if (!job) return;
    const key = `${job.id}:${job.status}`;
    if (announced.current.has(key)) return;
    announced.current.add(key);
    if (job.status === "running") toast(t("ウェブサイトを取得しています。"), "info");
    if (job.status === "completed") {
      if (job.total_new > 0) toast(t("検索が完了しました。新規ウェブサイトを {n} 件追加しました。", { n: job.total_new }), "success");
      else toast(t("検索が完了しました。該当するウェブサイトが見つかりませんでした。"), "warning");
    }
    if (job.status === "failed") toast(job.error_message || t("検索に失敗しました。"), "error");
    if (job.status === "cancelled") toast(t("検索を中止しました。"), "warning");
  }, [job, toast, t]);

  async function start() {
    if (!source) return;
    setStarting(true);
    try {
      let j: Job;
      if (importOnly || file) {
        if (!file) {
          toast(t("CSVファイルを選択してください。"), "warning");
          return;
        }
        j = await api.importCsv(source.id, file);
      } else {
        j = await api.startJob(source.id, maxCandidates ? Number(maxCandidates) : undefined);
      }
      toast(t("検索を開始しました。"), "info");
      setJob(j);
      onJobUpdate(j);
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("検索を開始できませんでした。"), "error");
    } finally {
      setStarting(false);
    }
  }

  async function cancel() {
    if (!job) return;
    try {
      setJob(await api.cancelJob(job.id));
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("中止できませんでした。"), "error");
    }
  }

  const contactPct = job && job.contacts_total ? Math.round((job.contacts_done / job.contacts_total) * 100) : 0;

  return (
    <section className="card p-5">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        {/* --- source selection --- */}
        <div className="space-y-4">
          <div>
            <label htmlFor="source" className="label text-sm">
              {t("検索元プラットフォームを選択")}
            </label>
            <select
              id="source"
              className="input text-base"
              value={sourceId}
              onChange={(e) => setSourceId(e.target.value ? Number(e.target.value) : "")}
              disabled={running}
            >
              <option value="">{t("— 検索元を選択してください —")}</option>
              {grouped.map((g) => (
                <optgroup key={g.cat} label={meta?.categories[g.cat] || t(CATEGORY_LABELS[g.cat])}>
                  {g.items.map((s) => (
                    <option key={s.id} value={s.id}>
                      {dn(s.source_name)}
                      {s.availability.length && !s.methods.every((m) => m === "csv_import") ? t("（設定が必要）") : ""}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>

          {source && (
            <div className="space-y-2 rounded-lg bg-slate-50 p-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <Badge label={meta?.categories[source.source_category] || source.source_category} cls="bg-white text-slate-600 ring-slate-200" />
                <Badge label={meta?.connection_types[source.connection_type] || source.connection_type} cls="bg-white text-slate-600 ring-slate-200" />
                {source.methods.map((m) => (
                  <Badge key={m} label={meta?.methods[m] || m} cls="bg-brand-50 text-brand-700 ring-brand-100" />
                ))}
              </div>
              {(source.description_display || source.description) && <p className="text-slate-600">{source.description_display || source.description}</p>}
              {unavailable && (
                <div className="rounded-md border border-amber-200 bg-amber-50 p-2 text-amber-800">
                  <div className="font-semibold">{t("このソースは現在利用できません")}</div>
                  <ul className="ml-4 list-disc">
                    {source.availability.map((a) => (
                      <li key={a}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="text-xs text-slate-500">
                {t("前回実行: {date}", { date: fmtDate(source.last_checked_at) })}
                {source.last_status && t("（{x}）", { x: t(SOURCE_LAST_STATUS[source.last_status] || source.last_status) })}
                {source.source_url && (
                  <>
                    {" · "}
                    <a className="link" href={source.source_url} target="_blank" rel="noopener noreferrer">
                      {t("ソースを開く")}
                    </a>
                  </>
                )}
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-end gap-3">
            {canImport && (
              <div className="min-w-[240px] flex-1">
                <label className="label">{t("CSVファイル（website_url, store_name 列）")}{importOnly ? "" : t("・任意")}</label>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".csv,text/csv"
                  className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium hover:file:bg-slate-200"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  disabled={running}
                />
              </div>
            )}
            {!importOnly && !file && (
              <div className="w-52">
                <label className="label" htmlFor="max">
                  {t("新規サイト数（任意）")}
                </label>
                <input
                  id="max"
                  type="number"
                  min={1}
                  max={20000}
                  placeholder={t("例: 10")}
                  title={t("これまでに見つかったサイトは除外され、数に含まれません。")}
                  className="input"
                  value={maxCandidates}
                  onChange={(e) => setMaxCandidates(e.target.value)}
                  disabled={running}
                />
              </div>
            )}
            <button
              type="button"
              className="btn-primary px-6 py-2.5 text-base"
              onClick={start}
              disabled={!source || starting || running || (unavailable && !file) || (importOnly && !file)}
            >
              {starting ? t("開始中…") : t("検索開始")}
            </button>
          </div>
        </div>

        {/* --- progress --- */}
        <div className="rounded-lg border border-slate-200 p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-700">{t("検索ステータス")}</h2>
            {job && <Badge {...JOB_STATUS[job.status]} label={t(JOB_STATUS[job.status].label)} />}
          </div>
          {!job ? (
            <p className="text-sm text-slate-500">{t("検索元を選択して「検索開始」を押してください。進捗がここに表示されます。")}</p>
          ) : (
            <div className="space-y-3 text-sm">
              <div className="font-medium text-slate-800">
                #{job.id} {dn(job.source_name)} — {job.message}
              </div>
              {running && (
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full w-1/3 animate-[progress_1.2s_ease-in-out_infinite] rounded-full bg-brand-500" />
                </div>
              )}
              <dl className="grid grid-cols-3 gap-2 sm:grid-cols-6">
                {[
                  ["候補", job.total_discovered],
                  ["新規", job.total_new],
                  ["重複", job.total_duplicates],
                  ["対象外", job.total_filtered],
                  ["無効URL", job.total_invalid],
                  ["接続失敗", job.total_failed],
                ].map(([k, v]) => (
                  <div key={k as string} className="rounded-md bg-slate-50 px-2 py-1.5 text-center">
                    <dt className="text-[11px] text-slate-500">{t(k as string)}</dt>
                    <dd className="text-base font-bold tabular-nums">{v}</dd>
                  </div>
                ))}
              </dl>
              {job.contacts_total > 0 && (
                <div>
                  <div className="mb-1 flex justify-between text-xs text-slate-600">
                    <span>{t("連絡先情報の抽出")}</span>
                    <span className="tabular-nums">
                      {job.contacts_done} / {job.contacts_total}{t("（{x}）", { x: `${contactPct}%` })}
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${contactPct}%` }} />
                  </div>
                </div>
              )}
              {!running && job.total_new > 0 && (
                <div className="rounded-md border border-slate-200 bg-slate-50 p-2.5">
                  <div className="mb-2 text-xs text-slate-600">
                    {t("この検索で見つかった {n} 件のサイト", { n: job.total_new })}
                    {job.contacts_done < job.contacts_total && <> — {t("連絡先の取得が終わるとメールアドレスが増えます。")}</>}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <CopyButtons filters={{ job_id: String(job.id) }} small />
                    <Link className="link text-xs" href={`/?job_id=${job.id}`}>
                      {t("これらのサイトだけを表示")}
                    </Link>
                  </div>
                </div>
              )}
              <div className="flex items-center gap-3">
                {running && (
                  <button className="btn-secondary px-3 py-1 text-xs" onClick={cancel} disabled={job.status === "cancelling"}>
                    {t("中止")}
                  </button>
                )}
                {job.events?.length > 0 && (
                  <button className="text-xs text-brand-600 hover:underline" onClick={() => setShowLog((v) => !v)}>
                    {showLog ? t("ログを隠す") : t("ログを表示（{n}）", { n: job.events.length })}
                  </button>
                )}
              </div>
              {showLog && (
                <ol className="max-h-48 space-y-0.5 overflow-auto rounded-md bg-slate-900 p-2 font-mono text-[11px] text-slate-100">
                  {job.events.map((e, i) => (
                    <li key={i} className={e.level === "error" ? "text-red-300" : e.level === "warning" ? "text-amber-300" : ""}>
                      {fmtDate(e.t).slice(-5)} {e.msg}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
