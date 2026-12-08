"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { consumeAdminTokenFromUrl } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const LINKS = [
  { href: "/", label: "ダッシュボード" },
  { href: "/jobs", label: "検索履歴" },
  { href: "/sources", label: "ソース管理" },
  { href: "/settings", label: "設定" },
];

export function NavLinks() {
  const pathname = usePathname();
  const { t } = useI18n();
  useEffect(() => consumeAdminTokenFromUrl(), []);
  return (
    <nav className="flex gap-1">
      {LINKS.map((l) => {
        const active = l.href === "/" ? pathname === "/" : pathname.startsWith(l.href);
        return (
          <Link
            key={l.href}
            href={l.href}
            className={`rounded-lg px-3 py-2 text-sm font-medium transition ${
              active ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {t(l.label)}
          </Link>
        );
      })}
    </nav>
  );
}
