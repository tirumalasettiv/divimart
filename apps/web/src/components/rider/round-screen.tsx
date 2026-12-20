"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Flag } from "@/components/admin/card";
import { LogOut } from "@/components/layout/log-out";
import { StopScreen } from "@/components/rider/stop-screen";
import { useRound } from "@/components/rider/use-round";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import type { Round, RoundStop } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDay, formatPaise } from "@/lib/format";
import { villageOf } from "@/lib/local-text";

/**
 * Opening a stop does not change the address: that would ask the server for a page, and there may be
 * no signal.
 */
export function RoundScreen() {
  const t = useTranslations("rider.round");
  const { round, waiting, refusals, isOffline, isLoading, problem, sync, record, dismiss } =
    useRound();
  const [openId, setOpenId] = useState<string | null>(null);
  const unsent = new Set(waiting.map((entry) => entry.stopId));
  const open = round?.stops.find((stop) => stop.id === openId);

  if (isLoading) return <Loading />;
  if (open) {
    return (
      <StopScreen
        key={open.id}
        stop={open}
        isDone={open.status !== "pending" || unsent.has(open.id)}
        onBack={() => setOpenId(null)}
        onRecord={async (entry) => {
          await record(entry);
          setOpenId(null);
        }}
      />
    );
  }
  return (
    <>
      <div aria-live="polite" className="flex flex-col gap-2 empty:hidden">
        {isOffline && (
          <p className="rounded-2xl bg-mango-soft px-4 py-3 text-sm font-semibold">
            {t("offline")}
          </p>
        )}
        {waiting.length > 0 && (
          <div className="flex items-center justify-between gap-3 rounded-2xl bg-mango-soft px-4 text-sm font-semibold">
            <span className="py-3">{t("waiting", { count: waiting.length })}</span>
            <button type="button" onClick={() => void sync()} className={textLink("shrink-0")}>
              {t("send")}
            </button>
          </div>
        )}
        {refusals.map(({ stopId, orderNumber, problem: refusal }) => (
          <div key={stopId} role="alert" className="rounded-2xl bg-blush px-4 py-3 text-sm">
            <p className="font-semibold text-brand-dark">
              {t("refused", { order: orderNumber, reason: refusal.title })}
            </p>
            <button
              type="button"
              onClick={() => {
                dismiss(stopId);
                if (round?.stops.some((s) => s.id === stopId && s.status === "pending")) {
                  setOpenId(stopId);
                }
              }}
              className={textLink()}
            >
              {t(refusal.code === "already_recorded" ? "dismiss" : "again")}
            </button>
          </div>
        ))}
      </div>
      {problem && <LoadError message={problem.title} onRetry={() => void sync()} />}
      {round ? (
        <RoundList round={round} unsent={unsent} onOpen={setOpenId} />
      ) : (
        !problem && (
          <div className="py-10">
            <h1 className="text-2xl font-bold tracking-tight">{t("none")}</h1>
            <p className="pt-2 pb-5 text-muted">{t("noneHint")}</p>
            <button type="button" onClick={() => void sync()} className={outlinePill()}>
              ↻
            </button>
          </div>
        )
      )}
      {waiting.length > 0 ? (
        <p className="pt-4 text-sm text-muted">{t("logOutWait")}</p>
      ) : (
        <LogOut />
      )}
    </>
  );
}

function RoundList({
  round,
  unsent,
  onOpen,
}: {
  round: Round;
  unsent: Set<string>;
  onOpen: (stopId: string) => void;
}) {
  const t = useTranslations("rider");
  const locale = useLocale();
  const isDone = (stop: RoundStop) => stop.status !== "pending" || unsent.has(stop.id);
  return (
    <>
      <h1 className="pt-3 text-2xl font-bold tracking-tight">{t("round.title")}</h1>
      <p className="text-muted">
        {t("round.route", {
          code: round.route_code,
          day: formatDay(round.delivery_date, locale),
        })}{" "}
        ·{" "}
        {t("round.done", {
          done: round.stops.filter(isDone).length,
          total: round.stops.length,
        })}
      </p>
      <p className="font-semibold">
        {t("round.toCollect", { amount: formatPaise(round.cod_due_paise) })}
      </p>
      <ol className="mt-4 divide-y divide-sand rounded-2xl border border-sand bg-white">
        {round.stops.map((stop) => (
          <li key={stop.id}>
            <button
              type="button"
              onClick={() => onOpen(stop.id)}
              className={cn(
                "flex w-full items-center gap-3 px-4 py-3.5 text-left",
                isDone(stop) && "opacity-55",
              )}
            >
              <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-ink font-bold text-white">
                {isDone(stop) ? "✓" : stop.sequence}
              </span>
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate text-lg leading-snug font-bold">
                  {stop.recipient_name}
                </span>
                <span className="truncate text-sm text-muted">
                  {villageOf(stop, locale)} · {stop.line1}
                </span>
                {stop.is_cod_defaulter && (
                  <span>
                    <Flag>{t("stop.defaulter")}</Flag>
                  </span>
                )}
              </span>
              <span className="shrink-0 text-right">
                {stop.cod_due_paise > 0 && (
                  <span className="block font-bold tabular-nums">
                    {formatPaise(stop.cod_due_paise)}
                  </span>
                )}
                {isDone(stop) && (
                  <span className="block max-w-24 text-sm text-muted">
                    {unsent.has(stop.id) ? t("round.unsent") : t(`stop.status.${stop.status}`)}
                  </span>
                )}
              </span>
            </button>
          </li>
        ))}
      </ol>
    </>
  );
}
