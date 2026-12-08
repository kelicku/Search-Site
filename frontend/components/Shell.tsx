"use client";

import { I18nProvider, LanguageSwitch, useI18n } from "@/lib/i18n";
import { NavLinks } from "./NavLinks";
import { ToastProvider } from "./Toast";

function Frame({ children }: { children: React.ReactNode }) {
  const { t, lang } = useI18n();
  return (
    <>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white">EC</div>
            <div>
              <div className="text-base font-bold leading-tight">{t("国内ECサイト探索システム")}</div>
              {lang === "ja" && <div className="text-xs text-slate-500">Japanese E-Commerce Website Discovery</div>}
            </div>
          </div>
          <div className="flex items-center gap-3">
            <NavLinks />
            <LanguageSwitch />
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1400px] px-6 py-6">{children}</main>
      <footer className="mx-auto max-w-[1400px] px-6 pb-8 text-xs leading-relaxed text-slate-500">
        {t("収集するのはウェブ上で公開されている情報のみです（robots.txt・アクセス制限を遵守）。メールアドレスをドメイン名から推測・生成することはありません。")}{" "}
        {t("取得した連絡先へ広告・宣伝メールを送信する場合は、特定電子メール法（オプトイン規制）および個人情報保護法を遵守してください。")}
      </footer>
    </>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  return (
    <I18nProvider>
      <ToastProvider>
        <Frame>{children}</Frame>
      </ToastProvider>
    </I18nProvider>
  );
}
