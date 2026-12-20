"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useState } from "react";
import { PaperOutcome } from "@/components/admin/paper-outcome";
import { SheetPage } from "@/components/admin/sheet-page";
import { textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { RoundStop } from "@/lib/api/types";
import { formatDay, formatMobile, formatPaise } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import { useLoaded } from "@/lib/use-loaded";

export function ManifestSheet({ batchId }: { batchId: string }) {
  const t = useTranslations("admin.sheet");
  const locale = useLocale();
  const [recording, setRecording] = useState<RoundStop | null>(null);
  const load = useCallback(
    () =>
      settle(
        api.POST("/api/v1/admin/batches/{batch_id}/manifest", {
          params: { path: { batch_id: batchId } },
        }),
      ),
    [batchId],
  );
  const { result, reload } = useLoaded(load);
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  const round = result.data;
  return (
    <SheetPage
      title={[t("manifest"), round.route_code, formatDay(round.delivery_date, locale)].join(" · ")}
    >
      <p className="flex justify-between border-b-2 border-ink py-2 font-bold">
        <span>{round.rider_name}</span>
        <span>
          {t("total")}: {formatPaise(round.cod_due_paise)}
        </span>
      </p>
      <ol>
        {round.stops.map((stop) => (
          <li key={stop.id} className="break-inside-avoid border-b border-ink py-3">
            <Stop stop={stop} />
            {round.status === "out" && stop.status === "pending" && (
              <button
                type="button"
                onClick={() => setRecording(stop)}
                className={textLink("print:hidden")}
              >
                {t("record")}
              </button>
            )}
          </li>
        ))}
      </ol>
      {recording && (
        <PaperOutcome
          stop={recording}
          onClose={() => setRecording(null)}
          onSaved={() => {
            setRecording(null);
            void reload();
          }}
        />
      )}
    </SheetPage>
  );
}

function Stop({ stop }: { stop: RoundStop }) {
  const t = useTranslations("admin.sheet");
  const tStop = useTranslations("rider.stop");
  const locale = useLocale();
  return (
    <div className="grid gap-x-6 gap-y-2 sm:grid-cols-[1fr_1fr_12rem] print:grid-cols-[1fr_1fr_12rem]">
      <div>
        <p className="font-bold">
          {stop.sequence}. {stop.recipient_name}
        </p>
        <p>{[stop.line1, stop.landmark].filter(Boolean).join(", ")}</p>
        <p>
          {villageOf(stop, locale)} {stop.pincode}
        </p>
        <p className="font-semibold">{formatMobile(stop.recipient_mobile)}</p>
        <p className="text-sm text-muted">{stop.order_number}</p>
      </div>
      <ul className="text-sm">
        {stop.items.map((item) => (
          <li key={item.id}>
            {item.qty} × {nameOf(item, locale)} {packOf(item, locale)}
          </li>
        ))}
      </ul>
      <div>
        <p className="text-lg font-bold">
          {stop.cod_due_paise
            ? t("collect", { amount: formatPaise(stop.cod_due_paise) })
            : t("prepaid")}
        </p>
        {stop.is_cod_defaulter && <p className="font-bold text-brand">{t("defaulter")}</p>}
        {stop.status === "pending" ? (
          <>
            <p className="mt-2 border-b border-ink pb-5 text-xs text-muted">{t("receivedBy")}</p>
            <p className="mt-2 h-14 border border-ink p-1 text-xs text-muted">{t("sign")}</p>
          </>
        ) : (
          <p className="font-semibold">{tStop(`status.${stop.status}`)}</p>
        )}
        {stop.failure_reason && <p className="text-sm">{stop.failure_reason}</p>}
        {stop.has_conflict && <p className="text-sm font-bold text-brand">{t("recorded")}</p>}
      </div>
    </div>
  );
}
