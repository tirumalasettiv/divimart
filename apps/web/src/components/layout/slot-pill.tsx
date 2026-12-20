"use client";

import { useLocale, useTranslations } from "next-intl";
import { TimeLeft } from "@/components/layout/time-left";
import { Clock, Truck } from "@/components/ui/icons";
import type { Slot } from "@/lib/api/types";
import { formatDay, formatDayTime } from "@/lib/format";

/** The delivery this week's orders join, and how long is left to order. */
export function SlotPill({ slot }: { slot: Slot }) {
  const t = useTranslations("header.slot");
  const locale = useLocale();
  const day = formatDay(slot.delivery_date, locale);

  return (
    <div className="ml-auto flex h-[42px] shrink-0 flex-col justify-center gap-[3px] rounded-full border border-paper/18 bg-paper/6 px-3 leading-none whitespace-nowrap">
      <span className="sr-only">
        {t("label", { day, cutoff: formatDayTime(slot.cutoff_at, locale) })}
      </span>
      <span
        aria-hidden="true"
        className="flex items-center gap-[5px] text-xs font-semibold text-paper"
      >
        <Truck />
        {day}
      </span>
      <span className="flex min-h-3 items-center gap-[5px] text-[11px] font-bold text-mango tabular-nums">
        <Clock size={12} weight={2.6} />
        <TimeLeft cutoffAt={slot.cutoff_at} />
      </span>
    </div>
  );
}
