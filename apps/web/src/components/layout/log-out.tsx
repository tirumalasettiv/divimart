"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { type Problem, UNREACHABLE } from "@/lib/api/result";
import { endSession } from "@/lib/api/session";

export function LogOut() {
  const t = useTranslations("common.action");
  const [problem, setProblem] = useState<Problem | null>(null);

  return (
    <div className="flex flex-col items-start pt-4">
      <Notice problem={problem} />
      <button
        type="button"
        onClick={() => endSession().catch(() => setProblem(UNREACHABLE))}
        className={textLink()}
      >
        {t("logOut")}
      </button>
    </div>
  );
}
