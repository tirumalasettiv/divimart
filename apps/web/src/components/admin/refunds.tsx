"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { Card } from "@/components/admin/card";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { AdminOrder } from "@/lib/api/types";
import { formatDayTime, formatPaise, parseRupees } from "@/lib/format";
import { useIntentKey } from "@/lib/use-intent-key";

export function Refunds({ detail, onChanged }: { detail: AdminOrder; onChanged: () => void }) {
  const t = useTranslations("admin.order");
  const locale = useLocale();
  const intentKey = useIntentKey();
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const paise = parseRupees(amount);

  async function refund(event: FormEvent) {
    event.preventDefault();
    if (!paise) return;
    setIsBusy(true);
    // What is left is part of the request, so refunding the same amount again later is a new one.
    const body = { order_id: detail.order.id, amount_paise: paise, note };
    const key = intentKey({ ...body, left: detail.refundable_paise });
    const refunded = await settle(
      api.POST("/api/v1/admin/refunds", {
        params: { header: { "Idempotency-Key": key } },
        body,
      }),
    );
    setIsBusy(false);
    setProblem(refunded.ok ? null : refunded.problem);
    if (!refunded.ok) return;
    setAmount("");
    setNote("");
    onChanged();
  }

  async function retry(refundId: string) {
    const retried = await settle(
      api.POST("/api/v1/admin/refunds/{refund_id}/retry", {
        params: { path: { refund_id: refundId } },
      }),
    );
    setProblem(retried.ok ? null : retried.problem);
    if (retried.ok) onChanged();
  }

  return (
    <Card title={t("refunds")}>
      <ul className="divide-y divide-sand">
        {detail.refunds.map((refund) => (
          <li key={refund.id} className="flex items-center justify-between gap-3 py-2">
            <span className="min-w-0">
              <span className="font-semibold">{t(`refundStatus.${refund.status}`)}</span>
              <span className="block text-sm text-muted">
                {[
                  t(`refundReason.${refund.reason}`),
                  refund.note,
                  formatDayTime(refund.processed_at ?? refund.requested_at, locale),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </span>
            <span className="flex flex-col items-end tabular-nums">
              {formatPaise(refund.amount_paise)}
              {refund.status === "failed" && (
                <button type="button" onClick={() => retry(refund.id)} className={textLink()}>
                  {t("refundRetry")}
                </button>
              )}
            </span>
          </li>
        ))}
      </ul>
      {detail.refundable_paise > 0 && (
        <form onSubmit={refund} className="flex flex-col gap-3 pt-2">
          <TextField
            label={t("refundAmount")}
            hint={t("refundLeft", { amount: formatPaise(detail.refundable_paise) })}
            inputMode="decimal"
            autoComplete="off"
            required
            pattern="\d{1,7}(\.\d{1,2})?"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
          />
          <TextField
            label={t("refundNote")}
            required
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <button
            type="submit"
            disabled={isBusy || !paise || !note.trim()}
            className={outlinePill()}
          >
            {t("refundDo")}
          </button>
        </form>
      )}
      <Notice problem={problem} />
    </Card>
  );
}
