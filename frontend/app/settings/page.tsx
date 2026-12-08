"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, getAdminToken, setAdminToken } from "@/lib/api";
import type { AppSetting } from "@/lib/types";
import { Badge } from "@/components/Badge";
import { useToast } from "@/components/Toast";
import { useI18n } from "@/lib/i18n";

const ORIGIN_BADGE: Record<AppSetting["origin"], { label: string; cls: string }> = {
  ui: { label: "設定済み", cls: "bg-emerald-50 text-emerald-700" },
  env: { label: "設定済み（初期値）", cls: "bg-sky-50 text-sky-700" },
  none: { label: "未設定", cls: "bg-slate-100 text-slate-500" },
};

export default function SettingsPage() {
  const toast = useToast();
  const { t } = useI18n();
  const [token, setToken] = useState("");
  const [authed, setAuthed] = useState(false);
  const [items, setItems] = useState<AppSetting[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      setItems(await api.settings());
      setAuthed(true);
    } catch (e) {
      setAuthed(false);
      if (e instanceof ApiError && e.status !== 401) toast(e.message, "error");
    }
  }, [toast]);

  useEffect(() => {
    const saved = getAdminToken();
    if (saved) {
      setToken(saved);
      load();
    }
  }, [load]);

  async function login() {
    setAdminToken(token.trim());
    try {
      setItems(await api.settings());
      setAuthed(true);
      toast(t("管理者として認証しました。"), "success");
    } catch (e) {
      setAuthed(false);
      toast(e instanceof ApiError ? e.message : t("認証に失敗しました。"), "error");
    }
  }

  async function save(values: Record<string, string | null>, done: string) {
    setSaving(true);
    try {
      setItems(await api.saveSettings(values));
      setEdits({});
      toast(t(done), "success");
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("保存に失敗しました。"), "error");
    } finally {
      setSaving(false);
    }
  }

  const changed = Object.fromEntries(Object.entries(edits).filter(([, v]) => v.trim() !== ""));
  const groups = Array.from(new Set(items.map((i) => i.group)));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-lg font-bold">{t("設定")}</h1>
          <p className="text-sm text-slate-500">
            {t("楽天・Yahoo!・gBizINFO・検索APIのキーを登録すると、それぞれの検索元が使えるようになります。キーは画面に表示されません（末尾4文字のみ）。")}
          </p>
        </div>
        {!authed && (
          <div className="flex items-end gap-2">
            <div>
              <label className="label" htmlFor="token">
                {t("管理者トークン")}
              </label>
              <input id="token" type="password" className="input w-64" value={token} onChange={(e) => setToken(e.target.value)} placeholder="ADMIN_TOKEN" />
            </div>
            <button className="btn-secondary" onClick={login}>
              {t("認証")}
            </button>
          </div>
        )}
      </div>

      {!authed ? (
        <div className="card p-6 text-sm text-slate-600">{t("設定を表示するには、管理者トークンで認証してください。")}</div>
      ) : (
        <>
          {groups.map((g) => (
            <section key={g} className="card p-5">
              <h2 className="mb-4 text-sm font-bold text-slate-700">{g}</h2>
              <div className="space-y-4">
                {items
                  .filter((i) => i.group === g)
                  .map((i) => (
                    <div key={i.key} className="grid gap-2 md:grid-cols-[280px_1fr_auto] md:items-start">
                      <div>
                        <label className="label mb-0" htmlFor={i.key}>
                          {i.label}
                        </label>
                        <div className="mt-1">
                          <Badge label={t(ORIGIN_BADGE[i.origin].label)} cls={ORIGIN_BADGE[i.origin].cls} />
                        </div>
                      </div>
                      <div>
                        <input
                          id={i.key}
                          type={i.secret ? "password" : "text"}
                          autoComplete="off"
                          className="input w-full"
                          value={edits[i.key] ?? ""}
                          placeholder={i.is_set ? t("現在の値: {v}（変更する場合のみ入力）", { v: i.value ?? "" }) : t("未設定")}
                          onChange={(e) => setEdits({ ...edits, [i.key]: e.target.value })}
                        />
                        {(i.help || i.url) && (
                          <p className="mt-1 text-xs text-slate-500">
                            {i.help}{" "}
                            {i.url && (
                              <a href={i.url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">
                                {t("取得ページ")}
                              </a>
                            )}
                          </p>
                        )}
                      </div>
                      <div>
                        {i.origin === "ui" && (
                          <button
                            className="btn-secondary"
                            disabled={saving}
                            onClick={() => {
                              if (window.confirm(t("「{label}」を削除しますか？", { label: i.label }))) save({ [i.key]: "" }, "削除しました。");
                            }}
                          >
                            {t("削除")}
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
              </div>
            </section>
          ))}
          <div className="flex justify-end">
            <button className="btn-primary" disabled={saving || Object.keys(changed).length === 0} onClick={() => save(changed, "設定を保存しました。")}>
              {saving ? t("保存中…") : t("保存")}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
