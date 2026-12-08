export const CATEGORY_LABELS: Record<string, string> = {
  ec_platform: "国内ECプラットフォーム",
  marketplace: "国内ECモール",
  directory: "ウェブサイト探索ディレクトリ",
};

export const JOB_STATUS: Record<string, { label: string; cls: string }> = {
  queued: { label: "待機中", cls: "bg-slate-100 text-slate-700" },
  running: { label: "実行中", cls: "bg-blue-100 text-blue-700" },
  completed: { label: "完了", cls: "bg-emerald-100 text-emerald-700" },
  failed: { label: "失敗", cls: "bg-red-100 text-red-700" },
  cancelling: { label: "中止処理中", cls: "bg-amber-100 text-amber-700" },
  cancelled: { label: "中止済み", cls: "bg-slate-200 text-slate-600" },
};

export const WEBSITE_STATUS: Record<string, { label: string; cls: string }> = {
  active: { label: "稼働中", cls: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  unreachable: { label: "接続不可", cls: "bg-red-50 text-red-700 ring-red-200" },
  robots_blocked: { label: "robots拒否", cls: "bg-amber-50 text-amber-700 ring-amber-200" },
  not_ec: { label: "EC未検出", cls: "bg-slate-50 text-slate-600 ring-slate-200" },
};

export const CONTACT_STATUS: Record<string, { label: string; cls: string }> = {
  pending: { label: "連絡先取得中", cls: "bg-slate-50 text-slate-500 ring-slate-200" },
  email_found: { label: "メールあり", cls: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  form_only: { label: "フォームのみ", cls: "bg-sky-50 text-sky-700 ring-sky-200" },
  page_only: { label: "連絡先ページのみ", cls: "bg-indigo-50 text-indigo-700 ring-indigo-200" },
  not_found: { label: "連絡先なし", cls: "bg-slate-50 text-slate-500 ring-slate-200" },
  blocked: { label: "アクセス制限", cls: "bg-amber-50 text-amber-700 ring-amber-200" },
  error: { label: "取得エラー", cls: "bg-red-50 text-red-700 ring-red-200" },
};

export const SOURCE_LAST_STATUS: Record<string, string> = {
  ok: "正常",
  partial: "一部エラー",
  unavailable: "利用不可",
  cancelled: "中止済み",
};

export function fmtDate(iso: string | null | undefined, withTime = true): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("ja-JP", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}
