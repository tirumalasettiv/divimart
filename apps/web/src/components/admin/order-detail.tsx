"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useState } from "react";
import { Card, Flag, Line } from "@/components/admin/card";
import { Packing } from "@/components/admin/packing";
import { Proof } from "@/components/admin/proof";
import { Refunds } from "@/components/admin/refunds";
import { textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { AdminOrder } from "@/lib/api/types";
import { formatDay, formatDayTime, formatMobile, formatPaise } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import { useLoaded } from "@/lib/use-loaded";

export function OrderDetail({ orderId }: { orderId: string }) {
  const t = useTranslations("admin.order");
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/admin/orders/{order_id}", { params: { path: { order_id: orderId } } }),
      ),
    [orderId],
  );
  const { result, reload } = useLoaded(load);
  return (
    <>
      <Link href="/admin/orders" className={textLink()}>
        {t("back")}
      </Link>
      {result === null && <Loading />}
      {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
      {result?.ok && <Detail detail={result.data} onChanged={reload} />}
    </>
  );
}

function Detail({ detail, onChanged }: { detail: AdminOrder; onChanged: () => void }) {
  const t = useTranslations();
  const locale = useLocale();
  const { order } = detail;
  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">{order.order_number}</h1>
      <p className="text-muted">
        {t(`orders.status.${order.status}`)} · {t(`admin.orders.state.${detail.payment_state}`)} ·{" "}
        {t("admin.dashboard.title", { day: formatDay(order.delivery_date, locale) })}
      </p>
      <p className="text-sm text-muted">
        {t("admin.order.placed", { when: formatDayTime(order.placed_at, locale) })}
      </p>
      <div className="grid gap-4 pt-5 lg:grid-cols-2">
        <Card title={t("admin.order.customer")}>
          {detail.is_cod_defaulter && <Flag>{t("admin.order.defaulter")}</Flag>}
          <p className="font-semibold">{order.address.recipient_name}</p>
          <p>{order.address.line1}</p>
          {order.address.landmark && <p>{order.address.landmark}</p>}
          <p>
            {villageOf(order.address, locale)} {order.address.pincode}
          </p>
          <Mobiles detail={detail} />
          <Link href={`/admin/customers/${detail.customer_id}`} className={textLink()}>
            {t("admin.order.openCustomer")}
          </Link>
        </Card>
        <Card title={t("admin.order.items")}>
          <ul className="divide-y divide-sand">
            {order.items.map((item) => (
              <li key={item.id} className="flex justify-between gap-3 py-2">
                <span className="min-w-0">
                  <span className="font-semibold">
                    {item.ordered_qty} × {nameOf(item, locale)}
                  </span>
                  <span className="block text-sm text-muted">
                    {packOf(item, locale)} ·{" "}
                    {t("admin.order.each", { price: formatPaise(item.unit_price_paise) })}
                    {item.final_qty < item.ordered_qty &&
                      ` · ${t("admin.order.got", { final: item.final_qty, ordered: item.ordered_qty })}`}
                    {item.substitute_for_item_id && ` · ${t("admin.order.sentInstead")}`}
                  </span>
                </span>
                <span className="tabular-nums">{formatPaise(item.line_total_paise)}</span>
              </li>
            ))}
          </ul>
          <dl className="border-t border-ink pt-2">
            <Line label={t("admin.order.fee")}>{formatPaise(order.delivery_fee_paise)}</Line>
            <Line label={t("admin.order.total")}>
              <strong>{formatPaise(order.total_paise)}</strong>
            </Line>
          </dl>
        </Card>
        {order.status === "locked" && <Packing detail={detail} onChanged={onChanged} />}
        {["delivered", "partially_delivered", "failed"].includes(order.status) && (
          <Proof orderId={order.id} />
        )}
        <Card title={t("admin.order.payments")}>
          <ul className="divide-y divide-sand">
            {detail.payments.map((payment) => (
              <li key={payment.method} className="flex justify-between gap-3 py-2">
                <span className="min-w-0">
                  <span className="font-semibold">{t(`admin.order.method.${payment.method}`)}</span>
                  <span className="block text-sm break-all text-muted">
                    {t(`admin.order.payment.${payment.status}`)}
                    {payment.captured_at && ` · ${formatDayTime(payment.captured_at, locale)}`}
                    {payment.razorpay_payment_id && ` · ${payment.razorpay_payment_id}`}
                  </span>
                </span>
                <span className="tabular-nums">{formatPaise(payment.amount_paise)}</span>
              </li>
            ))}
          </ul>
        </Card>
        {(detail.refunds.length > 0 || detail.refundable_paise > 0) && (
          <Refunds detail={detail} onChanged={onChanged} />
        )}
        <Card title={t("admin.order.history")}>
          <ol className="divide-y divide-sand">
            {detail.events.map((event) => (
              <li
                key={event.happened_at + event.status}
                className="flex justify-between gap-3 py-2"
              >
                <span className="font-semibold">{t(`orders.status.${event.status}`)}</span>
                <span className="text-sm text-muted">
                  {formatDayTime(event.happened_at, locale)}
                </span>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </>
  );
}

function Mobiles({ detail }: { detail: AdminOrder }) {
  const t = useTranslations("admin.order");
  const [full, setFull] = useState<{ customer_mobile: string; recipient_mobile: string }>();
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function reveal() {
    setIsBusy(true);
    const revealed = await settle(
      api.POST("/api/v1/admin/orders/{order_id}/reveal-mobile", {
        params: { path: { order_id: detail.order.id } },
      }),
    );
    setIsBusy(false);
    setProblem(revealed.ok ? null : revealed.problem);
    if (revealed.ok) setFull(revealed.data);
  }

  return (
    <div className="mt-3 border-t border-sand pt-2">
      <dl>
        <Line label={t("account")}>
          {full ? <Call mobile={full.customer_mobile} /> : detail.customer_mobile_masked}
        </Line>
        <Line label={t("recipient")}>
          {full ? <Call mobile={full.recipient_mobile} /> : detail.recipient_mobile_masked}
        </Line>
      </dl>
      <Notice problem={problem} />
      {!full && (
        <div className="flex flex-wrap items-center gap-x-3">
          <button type="button" disabled={isBusy} onClick={reveal} className={textLink()}>
            {t("reveal")}
          </button>
          <span className="text-sm text-muted">{t("revealHint")}</span>
        </div>
      )}
    </div>
  );
}

const Call = ({ mobile }: { mobile: string }) => (
  <a href={`tel:${mobile}`} className="font-semibold text-brand">
    {formatMobile(mobile)}
  </a>
);
