"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import type { OrderRow as Row } from "@/lib/api/types";
import { formatDay, formatPaise } from "@/lib/format";
import { villageOf } from "@/lib/local-text";

export function OrderRow({ order }: { order: Row }) {
  const t = useTranslations();
  const locale = useLocale();
  return (
    <Link
      href={`/admin/orders/${order.id}`}
      className="flex items-center justify-between gap-3 px-4 py-3"
    >
      <span className="flex min-w-0 flex-col">
        <span className="truncate font-bold">
          {order.recipient_name} · {villageOf(order, locale)}
        </span>
        <span className="text-sm text-muted">
          {order.order_number} · {order.customer_mobile_masked}
        </span>
        <span className="text-sm text-muted">
          {formatDay(order.delivery_date, locale)} · {t(`orders.status.${order.status}`)}
        </span>
      </span>
      <span className="flex shrink-0 flex-col items-end">
        <span className="font-bold tabular-nums">{formatPaise(order.total_paise)}</span>
        <span className="text-sm text-muted">{t(`admin.orders.state.${order.payment_state}`)}</span>
        {order.payment_state === "cod_due" && (
          <span className="text-sm text-muted tabular-nums">
            {t("admin.orders.cash", { amount: formatPaise(order.cod_due_paise) })}
          </span>
        )}
      </span>
    </Link>
  );
}
