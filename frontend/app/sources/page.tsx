"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, getAdminToken, setAdminToken } from "@/lib/api";
import { CATEGORY_LABELS, SOURCE_LAST_STATUS, fmtDate } from "@/lib/labels";
import type { Meta, Source, SourceCategory } from "@/lib/types";
import { Badge } from "@/components/Badge";
import { useToast } from "@/components/Toast";
import { useI18n } from "@/lib/i18n";

interface FormState {
  id?: number;
  source_name: string;
  source_category: SourceCategory;
  source_url: string;
  country: string;
  connection_type: string;
  connector_key: string;
  description: string;
  enabled: boolean;
  sort_order: number;
  configText: string;
  reset_state: boolean;
}

const EMPTY: FormState = {
  source_name: "",
  source_category: "directory",
  source_url: "",
  country: "JP",
  connection_type: "showcase_crawl",
  connector_key: "generic_directory",
  description: "",
  enabled: true,
  sort_order: 100,
  configText: "{}",
  reset_state: false,
};

export default function SourcesPage() {
  const toast = useToast();
  const { t, dn } = useI18n();
  const [token, setToken] = useState("");
  const [authed, setAuthed] = useState(false);
  const [sources, setSources] = useState<Source[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [form, setForm] = useState<FormState | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const [s, m] = await Promise.all([api.sources(true), api.meta()]);
      setSources(s);
      setMeta(m);
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("読み込みに失敗しました。"), "error");
    }
  }, [toast, t]);

  useEffect(() => {
    load();
    const t = getAdminToken();
    if (t) {
      setToken(t);
      api.adminCheck().then(() => setAuthed(true)).catch(() => setAuthed(false));
    }
  }, [load]);

  async function login() {
    setAdminToken(token.trim());
    try {
      await api.adminCheck();
      setAuthed(true);
      toast(t("管理者として認証しました。"), "success");
    } catch (e) {
      setAuthed(false);
      toast(e instanceof ApiError ? e.message : t("認証に失敗しました。"), "error");
    }
  }

  function edit(s: Source) {
    setForm({
      id: s.id,
      source_name: s.source_name,
      source_category: s.source_category,
      source_url: s.source_url || "",
      country: s.country,
      connection_type: s.connection_type,
      connector_key: s.connector_key,
      description: s.description || "",
      enabled: s.enabled,
      sort_order: s.sort_order,
      configText: JSON.stringify(s.config || {}, null, 2),
      reset_state: false,
    });
  }

  async function save() {
    if (!form) return;
    let config: Record<string, unknown>;
    try {
      config = JSON.parse(form.configText || "{}");
      if (typeof config !== "object" || Array.isArray(config) || config === null) throw new Error();
    } catch {
      toast(t("設定（JSON）の形式が正しくありません。"), "error");
      return;
    }
    const body = {
      source_name: form.source_name.trim(),
      source_category: form.source_category,
      source_url: form.source_url.trim() || null,
      country: form.country,
      connection_type: form.connection_type,
      connector_key: form.connector_key,
      description: form.description || null,
      enabled: form.enabled,
      sort_order: Number(form.sort_order) || 0,
      config,
    };
    setSaving(true);
    try {
      if (form.id) await api.updateSource(form.id, { ...body, reset_state: form.reset_state });
      else await api.createSource(body);
      toast(t("保存しました。"), "success");
      setForm(null);
      load();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("保存できませんでした。"), "error");
    } finally {
      setSaving(false);
    }
  }

  async function toggle(s: Source) {
    try {
      await api.updateSource(s.id, { enabled: !s.enabled });
      load();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("更新できませんでした。"), "error");
    }
  }

  async function remove(s: Source) {
    if (!confirm(t("「{name}」を削除しますか？（取得済みのウェブサイトは残ります）", { name: dn(s.source_name) }))) return;
    try {
      await api.deleteSource(s.id);
      toast(t("削除しました。"), "success");
      load();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("削除できませんでした。"), "error");
    }
  }

  const connector = meta?.connectors.find((c) => c.key === form?.connector_key);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-lg font-bold">{t("ソース管理")}</h1>
          <p className="text-sm text-slate-500">
            {t("探索ソース（ストアURLの取得元）の追加・編集・無効化・削除を行います。「ECプラットフォーム」（店舗が使う技術）とは別の概念です。")}
          </p>
        </div>
        <div className="flex items-end gap-2">
          <div>
            <label className="label" htmlFor="token">
              {t("管理者トークン")}
            </label>
            <input id="token" type="password" className="input w-64" value={token} onChange={(e) => setToken(e.target.value)} placeholder="ADMIN_TOKEN" />
          </div>
          <button className="btn-secondary" onClick={login}>
            {authed ? t("認証済み ✓") : t("認証")}
          </button>
          <button className="btn-primary" disabled={!authed} onClick={() => setForm({ ...EMPTY })}>
            {t("ソースを追加")}
          </button>
        </div>
      </div>

      <div className="card overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
            <tr>
              <th className="px-3 py-2.5">{t("有効")}</th>
              <th className="px-3 py-2.5">{t("ソース名")}</th>
              <th className="px-3 py-2.5">{t("カテゴリ")}</th>
              <th className="px-3 py-2.5">{t("接続方式")}</th>
              <th className="px-3 py-2.5">{t("コネクタ / 取得方法")}</th>
              <th className="px-3 py-2.5">{t("状態")}</th>
              <th className="px-3 py-2.5">{t("前回実行")}</th>
              <th className="px-3 py-2.5"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sources.map((s) => (
              <tr key={s.id} className={`align-top ${s.enabled ? "" : "bg-slate-50 text-slate-400"}`}>
                <td className="px-3 py-2.5">
                  <input type="checkbox" checked={s.enabled} disabled={!authed} onChange={() => toggle(s)} aria-label={t("有効")} />
                </td>
                <td className="px-3 py-2.5">
                  <div className="font-medium">{dn(s.source_name)}</div>
                  {s.source_url && (
                    <a className="link text-xs" href={s.source_url} target="_blank" rel="noopener noreferrer">
                      {s.source_url}
                    </a>
                  )}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5">{meta?.categories[s.source_category] || t(CATEGORY_LABELS[s.source_category])}</td>
                <td className="whitespace-nowrap px-3 py-2.5">{meta?.connection_types[s.connection_type] || s.connection_type}</td>
                <td className="px-3 py-2.5">
                  <div className="text-xs text-slate-500">{s.connector_label || s.connector_key}</div>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {s.methods.map((m) => (
                      <Badge key={m} label={meta?.methods[m] || m} cls="bg-brand-50 text-brand-700 ring-brand-100" />
                    ))}
                  </div>
                </td>
                <td className="max-w-[300px] px-3 py-2.5 text-xs">
                  {s.availability.length ? (
                    <span className="text-amber-700">{s.availability.join(" / ")}</span>
                  ) : (
                    <span className="text-emerald-700">{t("利用可能")}</span>
                  )}
                </td>
                <td className="max-w-[260px] px-3 py-2.5 text-xs">
                  <div>{fmtDate(s.last_checked_at)}</div>
                  {s.last_status && <div className="font-semibold">{t(SOURCE_LAST_STATUS[s.last_status] || s.last_status)}</div>}
                  {s.last_message && <div className="line-clamp-3 text-slate-500" title={s.last_message}>{s.last_message}</div>}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5">
                  <div className="flex gap-2">
                    <button className="btn-secondary px-3 py-1 text-xs" disabled={!authed} onClick={() => edit(s)}>
                      {t("編集")}
                    </button>
                    <button className="btn-danger px-3 py-1 text-xs" disabled={!authed} onClick={() => remove(s)}>
                      {t("削除")}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {form && (
        <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-6" onClick={() => setForm(null)}>
          <div className="card w-full max-w-3xl p-6" onClick={(e) => e.stopPropagation()}>
            <h2 className="mb-4 text-base font-bold">{form.id ? t("ソースを編集") : t("ソースを追加")}</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="label">{t("ソース名")}</label>
                <input className="input" value={form.source_name} onChange={(e) => setForm({ ...form, source_name: e.target.value })} />
              </div>
              <div>
                <label className="label">{t("ソースURL")}</label>
                <input className="input" value={form.source_url} onChange={(e) => setForm({ ...form, source_url: e.target.value })} placeholder="https://" />
              </div>
              <div>
                <label className="label">{t("カテゴリ")}</label>
                <select className="input" value={form.source_category} onChange={(e) => setForm({ ...form, source_category: e.target.value as SourceCategory })}>
                  {Object.entries(meta?.categories || CATEGORY_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label">{t("接続方式")}</label>
                <select className="input" value={form.connection_type} onChange={(e) => setForm({ ...form, connection_type: e.target.value })}>
                  {Object.entries(meta?.connection_types || {}).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label">{t("コネクタ")}</label>
                <select className="input" value={form.connector_key} onChange={(e) => setForm({ ...form, connector_key: e.target.value })}>
                  {meta?.connectors.map((c) => (
                    <option key={c.key} value={c.key}>
                      {c.label}{t("（{x}）", { x: c.key })}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="label">{t("国")}</label>
                  <input className="input" maxLength={2} value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value.toUpperCase() })} />
                </div>
                <div>
                  <label className="label">{t("表示順")}</label>
                  <input type="number" className="input" value={form.sort_order} onChange={(e) => setForm({ ...form, sort_order: Number(e.target.value) })} />
                </div>
              </div>
              <div className="sm:col-span-2">
                <label className="label">{t("説明")}</label>
                <textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="label">{t("設定（JSON・コネクタの既定値を上書き）")}</label>
                <textarea
                  className="input font-mono text-xs"
                  rows={10}
                  value={form.configText}
                  onChange={(e) => setForm({ ...form, configText: e.target.value })}
                  spellCheck={false}
                />
                {connector && (
                  <details className="mt-2 text-xs text-slate-600">
                    <summary className="cursor-pointer">
                      {t("コネクタの既定値と対応取得方法（{m}）", { m: connector.supported_methods.map((m) => m.label).join(t("、")) })}
                    </summary>
                    {connector.notes && <p className="mt-1">{connector.notes}</p>}
                    <pre className="mt-1 max-h-60 overflow-auto rounded bg-slate-900 p-2 text-[11px] text-slate-100">
                      {JSON.stringify(connector.default_config, null, 2)}
                    </pre>
                  </details>
                )}
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={form.enabled} onChange={(e) => setForm({ ...form, enabled: e.target.checked })} />
                {t("有効にする")}
              </label>
              {form.id && (
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={form.reset_state} onChange={(e) => setForm({ ...form, reset_state: e.target.checked })} />
                  {t("巡回位置（カーソル）をリセット")}
                </label>
              )}
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <button className="btn-secondary" onClick={() => setForm(null)}>
                {t("キャンセル")}
              </button>
              <button className="btn-primary" onClick={save} disabled={saving || !form.source_name.trim()}>
                {saving ? t("保存中…") : t("保存")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
