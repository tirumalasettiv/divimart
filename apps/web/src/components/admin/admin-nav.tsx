"use client";

import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import { cn } from "@/lib/cn";

const PAGES = [
  { name: "dashboard", href: "/admin" },
  { name: "orders", href: "/admin/orders" },
  { name: "delivery", href: "/admin/delivery" },
  { name: "customers", href: "/admin/customers" },
  { name: "catalog", href: "/admin/catalog" },
  { name: "complaints", href: "/admin/complaints" },
  { name: "reports", href: "/admin/reports" },
  { name: "settings", href: "/admin/settings" },
] as const;

export function AdminNav() {
  const t = useTranslations("admin.nav");
  const pathname = usePathname();
  return (
    <nav aria-label={t("label")} className="mx-auto max-w-5xl scroll-quiet overflow-x-auto px-4">
      <ul className="flex gap-1 pb-2">
        {PAGES.map(({ name, href }) => {
          const isCurrent = href === "/admin" ? pathname === href : pathname.startsWith(href);
          return (
            <li key={name}>
              <Link
                href={href}
                aria-current={isCurrent ? "page" : undefined}
                className={cn(
                  "flex h-11 items-center rounded-full px-4 text-[15px] font-semibold whitespace-nowrap text-parchment",
                  isCurrent && "bg-mango text-ink",
                )}
              >
                {t(name)}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
