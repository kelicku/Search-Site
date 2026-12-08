"use client";

import { useState } from "react";
import { api, ApiError, type WebsiteFilters } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/components/Toast";

/** Copy text to the clipboard. Falls back to a hidden text box where the Clipboard API is unavailable
 *  (e.g. the Docker version opened over plain http from another computer). */
export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* fall through */
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch {
    ok = false;
  }
  document.body.removeChild(ta);
  return ok;
}

type Props = {
  /** Which sites: the current filters, or { job_id } for one search. Copies every match, not just one page. */
  filters: WebsiteFilters;
  small?: boolean;
};

export function CopyButtons({ filters, small }: Props) {
  const { t } = useI18n();
  const toast = useToast();
  const [busy, setBusy] = useState<"url" | "email" | null>(null);

  async function copy(field: "url" | "email") {
    setBusy(field);
    try {
      const r = await api.copyList(field, filters);
      if (r.count === 0) {
        toast(field === "url" ? t("コピーするURLがありません。") : t("まだメールアドレスは見つかっていません。"), "warning");
        return;
      }
      const ok = await copyText(r.items.join("\n"));
      if (ok) toast(field === "url" ? t("URLを {n} 件コピーしました。", { n: r.count }) : t("メールアドレスを {n} 件コピーしました。", { n: r.count }), "success");
      else toast(t("コピーできませんでした。ブラウザがクリップボードへのアクセスを許可していません。"), "error");
    } catch (e) {
      toast(e instanceof ApiError ? e.message : t("コピーできませんでした。"), "error");
    } finally {
      setBusy(null);
    }
  }

  const cls = small ? "btn-secondary px-2 py-1 text-xs" : "btn-secondary";
  return (
    <>
      <button type="button" className={cls} disabled={busy !== null} onClick={(e) => { e.stopPropagation(); copy("url"); }}>
        {busy === "url" ? t("コピー中…") : (small ? t("URLをコピー") : t("URLをすべてコピー"))}
      </button>
      <button type="button" className={cls} disabled={busy !== null} onClick={(e) => { e.stopPropagation(); copy("email"); }}>
        {busy === "email" ? t("コピー中…") : (small ? t("メールをコピー") : t("メールアドレスをすべてコピー"))}
      </button>
    </>
  );
}
