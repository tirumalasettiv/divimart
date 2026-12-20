"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useState } from "react";
import { TimeLeft } from "@/components/layout/time-left";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import { formatDay, formatDayTime, formatPaise } from "@/lib/format";
import { useLoaded } from "@/lib/use-loaded";

const loadSummary = () => settle(api.GET("/api/v1/admin/slots/current/summary"));

/** The delivery that is open for orders now. */
export function SlotDashboard() {
  const t = useTranslations("admin.dashboard");
  const locale = useLocale();
  const { result, reload } = useLoaded(loadSummary);

  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  const slot = result.data;
  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">
        {t("title", { day: formatDay(slot.delivery_date, locale) })}
      </h1>
      <dl className="grid grid-cols-2 gap-3 pt-5 lg:grid-cols-4">
        <Figure label={t("orders")}>{slot.order_count}</Figure>
        <Figure label={t("close")} note={formatDayTime(slot.cutoff_at, locale)}>
          <TimeLeft cutoffAt={slot.cutoff_at} />
        </Figure>
        <Figure label={t("paidOnline")}>{formatPaise(slot.paid_online_paise)}</Figure>
        <Figure label={t("codDue")}>{formatPaise(slot.cod_due_paise)}</Figure>
      </dl>
      {slot.failed_refund_order_ids.length > 0 && (
        <div role="alert" className="mt-5 rounded-2xl bg-blush p-4 text-brand-dark">
          <p className="font-semibold">
            {t("failedRefunds", { count: slot.failed_refund_order_ids.length })}
          </p>
          {slot.failed_refund_order_ids.map((orderId) => (
            <Link key={orderId} href={`/admin/orders/${orderId}`} className={textLink("mr-4")}>
              {t("openOrder")}
            </Link>
          ))}
        </div>
      )}
      <CloseEarly slotId={slot.slot_id} onClosed={reload} />
    </>
  );
}

function Figure({ label, note, children }: { label: string; note?: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-2xl border border-sand bg-white p-4">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="text-xl font-bold tracking-tight tabular-nums">{children}</dd>
      {note && <dd className="text-[13px] text-muted">{note}</dd>}
    </div>
  );
}

function CloseEarly({ slotId, onClosed }: { slotId: string; onClosed: () => void }) {
  const t = useTranslations("admin.dashboard");
  const [isOpen, setIsOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);

  async function close(event: FormEvent) {
    event.preventDefault();
    const closed = await settle(
      api.POST("/api/v1/admin/slots/{slot_id}/close", {
        params: { path: { slot_id: slotId } },
        body: { reason },
      }),
    );
    setProblem(closed.ok ? null : closed.problem);
    if (!closed.ok) return;
    setIsOpen(false);
    setReason("");
    onClosed();
  }

  if (!isOpen) {
    return (
      <button type="button" onClick={() => setIsOpen(true)} className={textLink("mt-4")}>
        {t("closeNow")}
      </button>
    );
  }
  return (
    <form
      onSubmit={close}
      className="mt-5 flex max-w-md flex-col gap-3 rounded-2xl border border-sand bg-white p-4"
    >
      <p className="text-sm text-muted">{t("closeHint")}</p>
      <TextField
        label={t("closeReason")}
        required
        maxLength={500}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      />
      <Notice problem={problem} />
      <button type="submit" disabled={!reason.trim()} className={outlinePill()}>
        {t("closeNow")}
      </button>
    </form>
  );
}
