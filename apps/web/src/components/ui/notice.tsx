"use client";

import { useTranslations } from "next-intl";
import type { Problem } from "@/lib/api/result";

/** Says what the API said, word for word. Read out by screen readers as soon as it appears. */
export function Notice({ problem }: { problem: Problem | null }) {
  const t = useTranslations("common.error");
  return (
    <div role="alert" className="empty:hidden">
      {problem && (
        <p className="rounded-2xl bg-blush px-4 py-3 text-sm font-semibold text-brand-dark">
          {problem.title || t("network")}
        </p>
      )}
    </div>
  );
}
