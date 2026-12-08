"use client";

/**
 * Display language (English / 日本語).
 *
 * Japanese text stays in the components as the lookup key: t("検索開始") returns "Start search" in
 * English and the key itself in Japanese. Variables use {name} placeholders.
 * Server messages are translated by the API (it receives the language in the X-UI-Lang header).
 * Platform and source names are translated with dn(), from the API's display_names.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

export type Lang = "en" | "ja";
const STORAGE_KEY = "jpdisc.lang";
export const DEFAULT_LANG: Lang = "en";

export function storedLang(): Lang {
  if (typeof window === "undefined") return DEFAULT_LANG;
  const v = window.localStorage.getItem(STORAGE_KEY);
  return v === "ja" || v === "en" ? v : DEFAULT_LANG;
}

const EN: Record<string, string> = {
  // shell
  国内ECサイト探索システム: "Japanese EC Website Discovery",
  ダッシュボード: "Dashboard",
  検索履歴: "Search history",
  ソース管理: "Sources",
  設定: "Settings",
  "収集するのはウェブ上で公開されている情報のみです（robots.txt・アクセス制限を遵守）。メールアドレスをドメイン名から推測・生成することはありません。":
    "Only information published on the web is collected (robots.txt and access restrictions are respected). Email addresses are never guessed or generated from domain names.",
  "取得した連絡先へ広告・宣伝メールを送信する場合は、特定電子メール法（オプトイン規制）および個人情報保護法を遵守してください。":
    "Before sending advertising or sales email to collected contacts, comply with Japan's Act on Specified Electronic Mail (opt-in rules) and the Act on the Protection of Personal Information.",
  // generic
  "（{x}）": " ({x})",
  すべて: "All",
  あり: "Yes",
  なし: "No",
  保存: "Save",
  "保存中…": "Saving…",
  削除: "Delete",
  編集: "Edit",
  キャンセル: "Cancel",
  管理者トークン: "Admin token",
  認証: "Sign in",
  "認証済み ✓": "Signed in ✓",
  "管理者として認証しました。": "Signed in as administrator.",
  "認証に失敗しました。": "Sign-in failed.",
  "削除しました。": "Deleted.",
  "保存しました。": "Saved.",
  "読み込み中…": "Loading…",
  // categories & statuses
  国内ECプラットフォーム: "Japanese EC platforms",
  国内ECモール: "Japanese marketplaces",
  ウェブサイト探索ディレクトリ: "Website discovery directories",
  待機中: "Queued",
  実行中: "Running",
  完了: "Completed",
  失敗: "Failed",
  中止処理中: "Cancelling",
  中止済み: "Cancelled",
  稼働中: "Active",
  接続不可: "Unreachable",
  robots拒否: "Blocked by robots.txt",
  EC未検出: "No EC platform",
  連絡先取得中: "Checking contacts…",
  メールあり: "Email found",
  フォームのみ: "Form only",
  連絡先ページのみ: "Contact page only",
  連絡先なし: "No contact info",
  アクセス制限: "Access restricted",
  取得エラー: "Error",
  正常: "OK",
  一部エラー: "Partial errors",
  利用不可: "Unavailable",
  // search panel
  "ウェブサイトを取得しています。": "Retrieving websites.",
  "検索が完了しました。新規ウェブサイトを {n} 件追加しました。": "Search complete. Added {n} new websites.",
  "検索が完了しました。該当するウェブサイトが見つかりませんでした。": "Search complete. No matching websites were found.",
  "検索に失敗しました。": "Search failed.",
  "検索を中止しました。": "Search cancelled.",
  "CSVファイルを選択してください。": "Please choose a CSV file.",
  "検索を開始しました。": "Search started.",
  "検索を開始できませんでした。": "Could not start the search.",
  "中止できませんでした。": "Could not cancel.",
  検索元プラットフォームを選択: "Select a discovery source",
  "— 検索元を選択してください —": "— Choose a source —",
  "（設定が必要）": " (setup required)",
  このソースは現在利用できません: "This source is not available right now",
  "前回実行: {date}": "Last run: {date}",
  ソースを開く: "Open source page",
  "CSVファイル（website_url, store_name 列）": "CSV file (website_url, store_name columns)",
  "・任意": " · optional",
  "取得上限（任意）": "Max stores (optional)",
  "例: 200": "e.g. 200",
  "開始中…": "Starting…",
  検索開始: "Start search",
  検索ステータス: "Search status",
  "検索元を選択して「検索開始」を押してください。進捗がここに表示されます。":
    'Choose a source and press "Start search". Progress appears here.',
  候補: "Candidates",
  新規: "New",
  重複: "Duplicates",
  対象外: "Excluded",
  無効URL: "Invalid URLs",
  接続失敗: "Failed",
  連絡先情報の抽出: "Contact extraction",
  中止: "Cancel",
  ログを隠す: "Hide log",
  "ログを表示（{n}）": "Show log ({n})",
  // results
  "結果を読み込めませんでした。": "Could not load results.",
  "連絡先の再取得を開始しました。": "Re-checking contacts.",
  "再取得できませんでした。": "Could not re-check.",
  検索結果: "Results",
  "登録サイト {a} 件 ・ メールあり {b} 件 ・ 連絡先ページあり {c} 件": "{a} websites · {b} with email · {c} with contact page",
  "更新中…": "Refreshing…",
  更新: "Refresh",
  CSVエクスポート: "Export CSV",
  店舗名で検索: "Search by store name",
  "店舗名・URLの一部": "Part of a store name or URL",
  プラットフォーム: "Platform",
  未判定: "Not detected",
  取得元: "Discovery source",
  メールアドレス: "Email",
  お問い合わせページ: "Contact page",
  ステータス: "Status",
  並び順: "Sort by",
  "取得日（新しい順）": "Newest first",
  "取得日（古い順）": "Oldest first",
  "店舗名（昇順）": "Store name (A–Z)",
  "ジョブ #{id} の結果": "Results of job #{id}",
  解除: "Remove",
  条件をクリア: "Clear filters",
  店舗名: "Store name",
  ウェブサイトURL: "Website",
  取得日: "Discovered",
  フォーム: "Form",
  ページを開く: "Open page",
  "掲載ページ: {url}": "Found on: {url}",
  再取得: "Re-check",
  "条件に一致するウェブサイトはありません。": "No websites match these filters.",
  "まだウェブサイトがありません。検索元を選択して「検索開始」を押してください。":
    'No websites yet. Choose a source and press "Start search".',
  "{total} 件中 {from}–{to} 件を表示": "Showing {from}–{to} of {total}",
  表示件数: "Rows per page",
  "{n} 件": "{n} rows",
  前へ: "Previous",
  次へ: "Next",
  // dashboard / jobs
  "初期データを読み込めませんでした。": "Could not load initial data.",
  "検索履歴を読み込めませんでした。": "Could not load search history.",
  "実行した検索ジョブと、その結果・エラーを確認できます。行をクリックすると詳細ログを表示します。":
    "Your past searches with their results and errors. Click a row to see its detailed log.",
  "取得に失敗したソース（直近）": "Sources that failed (recent)",
  検索元: "Source",
  開始: "Started",
  終了: "Finished",
  連絡先: "Contacts",
  メッセージ: "Message",
  "（削除済み）": "(deleted)",
  結果を見る: "View results",
  "ログはありません。": "No log entries.",
  "まだ検索は実行されていません。": "No searches yet.",
  // sources admin
  "読み込みに失敗しました。": "Could not load.",
  "設定（JSON）の形式が正しくありません。": "The settings JSON is not valid.",
  "保存できませんでした。": "Could not save.",
  "更新できませんでした。": "Could not update.",
  "「{name}」を削除しますか？（取得済みのウェブサイトは残ります）": 'Delete "{name}"? (Websites already found are kept.)',
  "削除できませんでした。": "Could not delete.",
  "探索ソース（ストアURLの取得元）の追加・編集・無効化・削除を行います。「ECプラットフォーム」（店舗が使う技術）とは別の概念です。":
    'Add, edit, disable or delete discovery sources (where store URLs come from). This is separate from the "EC platform" (the technology a store runs on).',
  ソースを追加: "Add source",
  有効: "Enabled",
  ソース名: "Source name",
  カテゴリ: "Category",
  接続方式: "Connection type",
  "コネクタ / 取得方法": "Connector / methods",
  状態: "Availability",
  前回実行: "Last run",
  利用可能: "Available",
  ソースを編集: "Edit source",
  ソースURL: "Source URL",
  コネクタ: "Connector",
  国: "Country",
  表示順: "Display order",
  説明: "Description",
  "設定（JSON・コネクタの既定値を上書き）": "Settings (JSON, overrides the connector defaults)",
  "コネクタの既定値と対応取得方法（{m}）": "Connector defaults and supported methods ({m})",
  "、": ", ",
  有効にする: "Enabled",
  "巡回位置（カーソル）をリセット": "Reset crawl position (cursor)",
  // settings page
  設定済み: "Set",
  "設定済み（初期値）": "Set (default)",
  未設定: "Not set",
  "保存に失敗しました。": "Could not save.",
  "設定を保存しました。": "Settings saved.",
  "楽天・Yahoo!・gBizINFO・検索APIのキーを登録すると、それぞれの検索元が使えるようになります。キーは画面に表示されません（末尾4文字のみ）。":
    "Enter keys for Rakuten, Yahoo!, gBizINFO and a search API to enable those sources. Keys are never shown in full (only the last 4 characters).",
  "設定を表示するには、管理者トークンで認証してください。": "Sign in with the admin token to see the settings.",
  "現在の値: {v}（変更する場合のみ入力）": "Current: {v} (type only to change it)",
  取得ページ: "Get a key",
  "「{label}」を削除しますか？": 'Delete "{label}"?',
  // api client
  "サーバーに接続できません。バックエンドが起動しているか確認してください。": "Cannot connect to the server. Check that the app is running.",
  "エラーが発生しました（HTTP {status}）": "An error occurred (HTTP {status})",
  // new sites / copy / history
  "新規サイト数（任意）": "Number of new sites (optional)",
  "例: 10": "e.g. 10",
  "これまでに見つかったサイトは除外され、数に含まれません。": "Sites found by earlier searches are skipped and not counted.",
  "この検索で見つかった {n} 件のサイト": "{n} sites found by this search",
  "連絡先の取得が終わるとメールアドレスが増えます。": "more email addresses appear as contact checking finishes.",
  "これらのサイトだけを表示": "Show only these sites",
  "URLをすべてコピー": "Copy all URLs",
  "メールアドレスをすべてコピー": "Copy all emails",
  "コピー中…": "Copying…",
  "URLをコピー": "Copy URLs",
  "メールをコピー": "Copy emails",
  "コピーするURLがありません。": "There are no URLs to copy.",
  "まだメールアドレスは見つかっていません。": "No email addresses have been found yet.",
  "URLを {n} 件コピーしました。": "Copied {n} URLs.",
  "メールアドレスを {n} 件コピーしました。": "Copied {n} email addresses.",
  "コピーできませんでした。ブラウザがクリップボードへのアクセスを許可していません。": "Could not copy: the browser does not allow clipboard access.",
  "コピーできませんでした。": "Could not copy.",
  "これまでに見つかったすべてのサイト": "All sites found so far",
  "ここにあるサイトは次の検索では除外されます。": "These sites are skipped by future searches, so you never get them twice.",
  "一覧を表示": "View list",
  "さらに古い検索を表示": "Show older searches",
};

function format(s: string, vars?: Record<string, string | number>) {
  if (!vars) return s;
  return s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
}

export function translate(lang: Lang, key: string, vars?: Record<string, string | number>): string {
  return format(lang === "en" ? EN[key] ?? key : key, vars);
}

/** For code outside React components (e.g. the API client). */
export function translateNow(key: string, vars?: Record<string, string | number>): string {
  return translate(storedLang(), key, vars);
}

interface I18n {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
  /** Display name of a platform or source. */
  dn: (name: string | null | undefined) => string;
}

const Ctx = createContext<I18n>({
  lang: DEFAULT_LANG,
  setLang: () => {},
  t: (k, v) => translate(DEFAULT_LANG, k, v),
  dn: (n) => n || "",
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  // Static pages are pre-rendered in the default language; the stored choice applies after load.
  const [lang, setLangState] = useState<Lang>(DEFAULT_LANG);
  const [names, setNames] = useState<Record<string, string>>({});

  useEffect(() => {
    const l = storedLang();
    setLangState(l);
    document.documentElement.lang = l;
    document.title = l === "en" ? "Japanese EC Website Discovery" : "国内ECサイト探索システム";
    if (l === "en") {
      fetch("/api/meta", { headers: { "X-UI-Lang": "en" }, cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((m) => m?.display_names && setNames(m.display_names))
        .catch(() => {});
    }
  }, []);

  const setLang = useCallback((l: Lang) => {
    window.localStorage.setItem(STORAGE_KEY, l);
    window.location.reload(); // reload so every screen and server message switches together
  }, []);

  const value = useMemo<I18n>(
    () => ({
      lang,
      setLang,
      t: (k, v) => translate(lang, k, v),
      dn: (n) => (n ? (lang === "en" ? names[n] ?? n : n) : ""),
    }),
    [lang, names, setLang],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n() {
  return useContext(Ctx);
}

export function LanguageSwitch() {
  const { lang, setLang } = useI18n();
  return (
    <div className="flex overflow-hidden rounded-lg border border-slate-200 text-xs font-medium" role="group" aria-label="Language">
      {(["en", "ja"] as const).map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => l !== lang && setLang(l)}
          className={`px-2.5 py-1.5 ${l === lang ? "bg-brand-600 text-white" : "bg-white text-slate-600 hover:bg-slate-50"}`}
          aria-pressed={l === lang}
        >
          {l === "en" ? "English" : "日本語"}
        </button>
      ))}
    </div>
  );
}
