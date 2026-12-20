"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useState } from "react";
import { usePayment } from "@/components/checkout/use-payment";
import { PageTitle } from "@/components/layout/page-title";
import { ReportProblem } from "@/components/orders/report-problem";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { outlinePill, primaryPill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { Order } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDate, formatDay, formatDayTime, formatPaise, formatWeekday } from "@/lib/format";
import { nameOf } from "@/lib/local-text";
import { dayBefore, type OrderStep, orderSteps } from "@/lib/order-steps";
import { useIntentKey } from "@/lib/use-intent-key";
import { useLoaded } from "@/lib/use-loaded";
import { useNow } from "@/lib/use-now";

const SUPPORT_PHONE = process.env.NEXT_PUBLIC_SUPPORT_PHONE;

export function TrackScreen({ orderId }: { orderId: string }) {
  const t = useTranslations("orders.track");
  const load = useCallback(
    () => settle(api.GET("/api/v1/orders/{order_id}", { params: { path: { order_id: orderId } } })),
    [orderId],
  );
  const { result, reload } = useLoaded(load);
  return (
    <>
      <PageTitle
        title={t("title")}
        subtitle={result?.ok ? result.data.order_number : undefined}
        backTo="/orders"
      />
      <main className="flex-1 scroll-quiet px-6 pt-4 pb-27">
        {result === null && <Loading />}
        {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
        {result?.ok && <Tracked order={result.data} onChanged={reload} />}
      </main>
    </>
  );
}

function Tracked({ order, onChanged }: { order: Order; onChanged: () => void }) {
  const t = useTranslations("orders");
  const locale = useLocale();
  if (order.status === "pending_payment") return <Unpaid order={order} />;

  const steps = orderSteps(order.status);
  if (!steps) {
    const isUnpaid = order.status === "payment_expired";
    return (
      <div className="flex flex-col gap-4 pt-4">
        <h2 className="text-3xl font-semibold tracking-tight">{t(`status.${order.status}`)}</h2>
        {isUnpaid && <p className="text-[15px] text-muted">{t("track.expiredHint")}</p>}
        {order.status === "cancelled" && (
          <p className="text-[15px] text-muted">{t("track.cancelledHint")}</p>
        )}
        <Refunded order={order} />
        <BackToShop />
      </div>
    );
  }

  const when: Record<OrderStep, string> = {
    placed: formatDayTime(order.placed_at, locale),
    closes: formatDayTime(order.cutoff_at, locale),
    packed: formatDay(dayBefore(order.delivery_date), locale),
    out: formatDay(order.delivery_date, locale),
    delivered: formatDay(order.delivery_date, locale),
  };
  return (
    <>
      <p className="text-xs font-semibold tracking-[0.12em] text-muted">{t("track.arriving")}</p>
      <h2 className="mt-1 text-[34px] leading-tight font-semibold tracking-tight">
        {formatWeekday(order.delivery_date, locale)}, {formatDate(order.delivery_date, locale)}
      </h2>
      {order.is_slot_open && (
        <p className="mt-1.5 text-sm text-muted">
          {t("track.orderMore", { cutoff: formatDayTime(order.cutoff_at, locale) })}
        </p>
      )}
      <ol className="mt-7 border-t border-ink pt-5">
        {steps.map(({ step, state }, index) => (
          <li
            key={step}
            aria-current={state === "current" ? "step" : undefined}
            className="flex gap-4"
          >
            <div className="flex w-3.5 flex-col items-center pt-[7px]">
              <span
                className={cn(
                  "size-3 shrink-0 rounded-full",
                  state === "done" && "bg-ink",
                  state === "current" && "bg-brand ring-5 ring-blush",
                  state === "next" && "border-[1.5px] border-sand-deep",
                )}
              />
              {index < steps.length - 1 && (
                <span className="mt-1 min-h-[30px] w-px flex-1 bg-sand-dark" />
              )}
            </div>
            <div className="flex flex-col pb-5">
              <span className="text-lg leading-snug font-bold">{t(`track.${step}`)}</span>
              <span className="text-sm text-muted">{when[step]}</span>
            </div>
          </li>
        ))}
      </ol>
      {order.cod_due_paise > 0 && (
        <div className="flex justify-between border-t border-sand py-4 text-[15px]">
          <span className="text-muted">{t("done.dueOnDelivery")}</span>
          <span className="font-semibold">{formatPaise(order.cod_due_paise)}</span>
        </div>
      )}
      <ShortItems order={order} />
      <Refunded order={order} />
      {["delivered", "partially_delivered"].includes(order.status) && (
        <ReportProblem order={order} />
      )}
      {order.can_cancel && <CancelOrder order={order} onCancelled={onChanged} />}
      {SUPPORT_PHONE && (
        <a href={`tel:${SUPPORT_PHONE}`} className={outlinePill("mt-3")}>
          {t("track.call")}
        </a>
      )}
    </>
  );
}

function ShortItems({ order }: { order: Order }) {
  const t = useTranslations("orders.track");
  const locale = useLocale();
  const short = order.items.filter((item) => item.final_qty < item.ordered_qty);
  const sentInstead = order.items.filter((item) => item.substitute_for_item_id !== null);
  if (short.length === 0) return null;
  return (
    <div className="border-t border-sand py-4 text-[15px]">
      <h3 className="font-semibold">{t("shortTitle")}</h3>
      <ul className="text-muted">
        {short.map((item) => (
          <li key={item.id}>
            {t("short", {
              name: nameOf(item, locale),
              final: item.final_qty,
              ordered: item.ordered_qty,
            })}
          </li>
        ))}
        {sentInstead.map((item) => (
          <li key={item.id}>
            {t("sentInstead", { qty: item.ordered_qty, name: nameOf(item, locale) })}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Refunded({ order }: { order: Order }) {
  const t = useTranslations("orders.track");
  if (order.refunded_paise === 0) return null;
  return (
    <div className="flex justify-between border-t border-sand py-4 text-[15px]">
      <span className="text-muted">{t("refund")}</span>
      <span className="font-semibold">{formatPaise(order.refunded_paise)}</span>
    </div>
  );
}

function CancelOrder({ order, onCancelled }: { order: Order; onCancelled: () => void }) {
  const t = useTranslations("orders.track");
  const intentKey = useIntentKey();
  const [isAsking, setIsAsking] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  async function cancel() {
    setIsBusy(true);
    const cancelled = await settle(
      api.POST("/api/v1/orders/{order_id}/cancel", {
        params: {
          path: { order_id: order.id },
          header: { "Idempotency-Key": intentKey({ cancel: order.id }) },
        },
      }),
    );
    setIsBusy(false);
    setProblem(cancelled.ok ? null : cancelled.problem);
    if (cancelled.ok) onCancelled();
  }

  return (
    <>
      <button type="button" onClick={() => setIsAsking(true)} className={textLink("w-full")}>
        {t("cancel")}
      </button>
      {isAsking && (
        <Sheet title={t("cancelTitle")} onClose={() => setIsAsking(false)}>
          <p className="pb-4 text-[15px] text-muted">{t("cancelHint")}</p>
          <Notice problem={problem} />
          <button
            type="button"
            disabled={isBusy}
            onClick={cancel}
            className={outlinePill("mt-2 border-brand text-brand")}
          >
            {t("cancelYes")}
          </button>
          <button type="button" onClick={() => setIsAsking(false)} className={outlinePill("mt-3")}>
            {t("cancelNo")}
          </button>
        </Sheet>
      )}
    </>
  );
}

function Unpaid({ order }: { order: Order }) {
  const t = useTranslations("orders.track");
  const locale = useLocale();
  const now = useNow(1);
  const payment = usePayment();
  const [problem, setProblem] = useState<Problem | null>(null);
  const expiresAt = order.payment_expires_at;
  const isTooLate = now !== null && expiresAt !== null && Date.parse(expiresAt) <= now;

  if (isTooLate) {
    return (
      <div className="flex flex-col gap-4 pt-4">
        <h2 className="text-3xl font-semibold tracking-tight">{t("expired")}</h2>
        <p className="text-[15px] text-muted">{t("expiredHint")}</p>
        <BackToShop />
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-4 pt-4">
      <h2 className="text-3xl font-semibold tracking-tight">{t("waiting")}</h2>
      {expiresAt && (
        <p className="text-[15px] text-muted">
          {t("waitingHint", { time: formatDayTime(expiresAt, locale) })}
        </p>
      )}
      <Notice problem={problem} />
      <button
        type="button"
        onClick={async () => setProblem(await payment.start(order.id))}
        className={primaryPill()}
      >
        {t("payNow", { amount: formatPaise(order.online_payable_paise) })}
        <ArrowCircle />
      </button>
      {payment.sheet}
    </div>
  );
}

function BackToShop() {
  const t = useTranslations("common.action");
  return (
    <Link href="/" className={primaryPill()}>
      {t("backToShop")}
      <ArrowCircle />
    </Link>
  );
}
