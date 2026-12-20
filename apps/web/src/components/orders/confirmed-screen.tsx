"use client";

import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { primaryPill, textLink } from "@/components/ui/button-class";
import { Tick } from "@/components/ui/icons";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { Order } from "@/lib/api/types";
import { formatDate, formatDay, formatPaise, formatTime, formatWeekday } from "@/lib/format";

const CHECK_EVERY_MS = 1500;
const MAX_CHECKS = 40;

/** Asks the API until the payment is confirmed. Only the API can say that it is. */
function useSettledOrder(orderId: string) {
  const [result, setResult] = useState<Result<Order> | null>(null);
  const [checks, setChecks] = useState(0);
  const isWaiting = !result || (result.ok && result.data.status === "pending_payment");
  const hasGivenUp = checks >= MAX_CHECKS;

  useEffect(() => {
    if (!isWaiting || hasGivenUp) return;
    let isCurrent = true;
    const timer = setTimeout(
      async () => {
        const order = await settle(
          api.GET("/api/v1/orders/{order_id}", { params: { path: { order_id: orderId } } }),
        );
        if (!isCurrent) return;
        setResult(order);
        setChecks((count) => count + 1);
      },
      checks === 0 ? 0 : CHECK_EVERY_MS,
    );
    return () => {
      isCurrent = false;
      clearTimeout(timer);
    };
  }, [orderId, checks, isWaiting, hasGivenUp]);

  return { result, isWaiting, hasGivenUp };
}

export function ConfirmedScreen({ orderId }: { orderId: string }) {
  const t = useTranslations("orders.done");
  const { result, isWaiting, hasGivenUp } = useSettledOrder(orderId);

  return (
    <main className="flex flex-1 scroll-quiet flex-col px-6 pt-6 pb-5">
      {result && !result.ok && <LoadError message={result.problem.title} />}
      {result?.ok && !isWaiting && <Confirmed order={result.data} />}
      {isWaiting && (
        <div aria-live="polite" className="flex flex-col gap-2 pt-10">
          <h1 className="text-3xl font-semibold tracking-tight">{t("confirming")}</h1>
          <p className="text-[15px] text-muted">{hasGivenUp ? t("slow") : t("confirmingHint")}</p>
          {hasGivenUp ? (
            <Link href={`/orders/${orderId}`} className={primaryPill("mt-6")}>
              {t("track")}
              <ArrowCircle />
            </Link>
          ) : (
            <Loading rows={3} />
          )}
        </div>
      )}
    </main>
  );
}

function Confirmed({ order }: { order: Order }) {
  const t = useTranslations();
  const locale = useLocale();
  const label = "text-xs font-semibold tracking-[0.1em] text-muted";
  return (
    <>
      <Tick />
      <h1 className="mt-5 text-[34px] leading-[1.1] font-semibold tracking-tight">
        {t("orders.done.title")}
      </h1>
      <p className="mt-2.5 text-sm text-muted">
        {t("orders.done.sms", { number: order.order_number })}
      </p>
      <div className="mt-7 grid grid-cols-2 border-t border-b border-t-ink border-b-sand">
        <div className="flex flex-col gap-1 border-r border-sand py-4 pr-3">
          <h2 className={label}>{t("orders.done.ordersClose")}</h2>
          <p className="text-lg leading-snug font-semibold">
            {formatDay(order.cutoff_at, locale)}
            <br />
            {formatTime(order.cutoff_at, locale)}
          </p>
        </div>
        <div className="flex flex-col gap-1 py-4 pl-4">
          <h2 className={label}>{t("orders.done.delivery")}</h2>
          <p className="text-lg leading-snug font-semibold text-brand">
            {formatWeekday(order.delivery_date, locale)}
            <br />
            {formatDate(order.delivery_date, locale)}
          </p>
        </div>
      </div>
      <dl className="flex flex-col gap-2.5 border-b border-sand py-4.5 text-[15px]">
        <div className="flex justify-between">
          <dt className="text-muted">{t("orders.done.paidOnline")}</dt>
          <dd>{formatPaise(order.online_payable_paise)}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-muted">{t("orders.done.dueOnDelivery")}</dt>
          <dd>{formatPaise(order.cod_payable_paise)}</dd>
        </div>
        <div className="flex justify-between font-semibold">
          <dt>{t("cart.review.total")}</dt>
          <dd>{formatPaise(order.total_paise)}</dd>
        </div>
      </dl>
      <p className="mt-4 mb-6 text-sm leading-normal text-muted">{t("orders.done.joins")}</p>
      <Link href={`/orders/${order.id}`} className={primaryPill("mt-auto")}>
        {t("orders.done.track")}
        <ArrowCircle />
      </Link>
      <Link href="/" className={textLink("min-h-12 text-[15px]")}>
        {t("common.action.backToShop")}
      </Link>
    </>
  );
}
