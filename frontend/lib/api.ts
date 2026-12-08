import type { AppSetting, Facets, Job, Meta, Source, WebsitePage } from "./types";
import { storedLang, translateNow } from "./i18n";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const ADMIN_TOKEN_KEY = "jpdisc.adminToken";

export function getAdminToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(ADMIN_TOKEN_KEY) || "";
}

/** The desktop app opens the browser with #admin_token=… so administrators need not type it. */
export function consumeAdminTokenFromUrl() {
  if (typeof window === "undefined") return;
  const m = window.location.hash.match(/admin_token=([^&]+)/);
  if (!m) return;
  setAdminToken(decodeURIComponent(m[1]));
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
}

export function setAdminToken(token: string) {
  if (token) window.localStorage.setItem(ADMIN_TOKEN_KEY, token);
  else window.localStorage.removeItem(ADMIN_TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}, admin = false): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  if (admin) headers.set("X-Admin-Token", getAdminToken());
  headers.set("X-UI-Lang", storedLang()); // server messages in the chosen language
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers, cache: "no-store" });
  } catch {
    throw new ApiError(0, translateNow("サーバーに接続できません。バックエンドが起動しているか確認してください。"));
  }
  if (!res.ok) {
    let msg = translateNow("エラーが発生しました（HTTP {status}）", { status: res.status });
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join(" / ");
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export type WebsiteFilters = {
  q?: string;
  platform?: string;
  source_id?: string;
  has_email?: string;
  has_contact?: string;
  status?: string;
  job_id?: string;
  sort?: string;
};

export function filtersToQuery(f: WebsiteFilters, extra: Record<string, string | number> = {}): string {
  const p = new URLSearchParams();
  Object.entries({ ...f, ...extra }).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v) !== "") p.set(k, String(v));
  });
  return p.toString();
}

export const api = {
  meta: () => request<Meta>("/api/meta"),
  sources: (includeDisabled = false) => request<Source[]>(`/api/sources?include_disabled=${includeDisabled}`),
  startJob: (sourceId: number, maxCandidates?: number) =>
    request<Job>("/api/jobs", { method: "POST", body: JSON.stringify({ source_id: sourceId, max_candidates: maxCandidates || null }) }),
  importCsv: (sourceId: number, file: File) => {
    const fd = new FormData();
    fd.set("source_id", String(sourceId));
    fd.set("file", file);
    return request<Job>("/api/jobs/import", { method: "POST", body: fd });
  },
  job: (id: number) => request<Job>(`/api/jobs/${id}`),
  jobs: (limit = 100, offset = 0) => request<Job[]>(`/api/jobs?limit=${limit}&offset=${offset}`),
  cancelJob: (id: number) => request<Job>(`/api/jobs/${id}/cancel`, { method: "POST" }),
  websites: (f: WebsiteFilters, page: number, pageSize: number) =>
    request<WebsitePage>(`/api/websites?${filtersToQuery(f, { page, page_size: pageSize })}`),
  facets: () => request<Facets>("/api/websites/facets"),
  copyList: (field: "url" | "email", f: WebsiteFilters) =>
    request<{ count: number; items: string[] }>(`/api/websites/copy-list?${filtersToQuery(f, { field })}`),
  recheck: (id: number) => request(`/api/websites/${id}/recheck`, { method: "POST" }),
  exportUrl: (f: WebsiteFilters) => `/api/websites/export.csv?${filtersToQuery(f, { lang: storedLang() })}`,
  // admin
  adminCheck: () => request<{ ok: boolean }>("/api/admin/check", { method: "POST" }, true),
  createSource: (body: Partial<Source>) => request<Source>("/api/sources", { method: "POST", body: JSON.stringify(body) }, true),
  updateSource: (id: number, body: Partial<Source> & { reset_state?: boolean }) =>
    request<Source>(`/api/sources/${id}`, { method: "PUT", body: JSON.stringify(body) }, true),
  deleteSource: (id: number) => request<void>(`/api/sources/${id}`, { method: "DELETE" }, true),
  settings: () => request<AppSetting[]>("/api/settings", {}, true),
  saveSettings: (values: Record<string, string | null>) =>
    request<AppSetting[]>("/api/settings", { method: "PUT", body: JSON.stringify({ values }) }, true),
};
