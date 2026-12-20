"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { Link } from "@/i18n/navigation";

/** A page made to be printed. The browser prints Telugu names correctly, or saves a PDF. */
export function SheetPage({
  title,
  isFinal = true,
  children,
}: {
  title: string;
  isFinal?: boolean;
  children: ReactNode;
}) {
  const t = useTranslations("admin.sheet");
  return (
    <>
      <div className="flex items-center justify-between gap-3 pb-4 print:hidden">
        <Link href="/admin/delivery" className={textLink()}>
          {t("back")}
        </Link>
        <button type="button" onClick={() => window.print()} className={outlinePill("w-auto")}>
          {t("print")}
        </button>
      </div>
      <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
      {!isFinal && (
        <p className="my-3 border-2 border-brand px-3 py-2 font-bold text-brand">
          {t("provisional")}
        </p>
      )}
      {children}
    </>
  );
}
