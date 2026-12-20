"use client";

import { useTranslations } from "next-intl";
import { outlinePill } from "@/components/ui/button-class";

export function LoadError({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const t = useTranslations("common");
  return (
    <div role="alert" className="flex flex-col gap-4 py-10">
      <p className="text-lg font-semibold">{message || t("error.load")}</p>
      <button
        type="button"
        onClick={onRetry ?? (() => window.location.reload())}
        className={outlinePill()}
      >
        {t("action.retry")}
      </button>
    </div>
  );
}
