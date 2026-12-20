"use client";

import { useTranslations } from "next-intl";
import { timeLeft } from "@/lib/countdown";
import { useNow } from "@/lib/use-now";

/** How long is left to order. Empty while the server renders. */
export function TimeLeft({ cutoffAt }: { cutoffAt: string }) {
  const t = useTranslations("header.slot");
  const now = useNow(60);
  const left = now === null ? null : timeLeft(cutoffAt, now);
  switch (left?.kind) {
    case "days":
      return t("daysLeft", left);
    case "hours":
      return t("hoursLeft", left);
    case "closed":
      return t("closed");
    default:
      return null;
  }
}
