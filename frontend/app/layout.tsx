import type { Metadata } from "next";
import "./globals.css";
import { NavLinks } from "@/components/NavLinks";
import { ToastProvider } from "@/components/Toast";

export const metadata: Metadata = {
  title: "国内ECサイト探索システム",
  description: "国内のECプラットフォーム・モール・ディレクトリからオンラインストアを探索します。",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja">
      <body className="min-h-screen font-sans">
        <ToastProvider>
          <header className="border-b border-slate-200 bg-white">
            <div className="mx-auto flex max-w-[1400px] items-center justify-between gap-4 px-6 py-3">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white">EC</div>
                <div>
                  <div className="text-base font-bold leading-tight">国内ECサイト探索システム</div>
                  <div className="text-xs text-slate-500">Japanese E-Commerce Website Discovery</div>
                </div>
              </div>
              <NavLinks />
            </div>
          </header>
          <main className="mx-auto max-w-[1400px] px-6 py-6">{children}</main>
          <footer className="mx-auto max-w-[1400px] px-6 pb-8 text-xs leading-relaxed text-slate-500">
            収集するのはウェブ上で公開されている情報のみです（robots.txt・アクセス制限を遵守）。メールアドレスをドメイン名から推測・生成することはありません。
            取得した連絡先へ広告・宣伝メールを送信する場合は、特定電子メール法（オプトイン規制）および個人情報保護法を遵守してください。
          </footer>
        </ToastProvider>
      </body>
    </html>
  );
}
