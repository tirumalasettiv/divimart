"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useCart } from "@/components/cart/cart-provider";
import { LogOut } from "@/components/layout/log-out";
import { PageTitle } from "@/components/layout/page-title";
import { outlinePill } from "@/components/ui/button-class";
import { ArrowRight } from "@/components/ui/icons";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { Order } from "@/lib/api/types";
import { formatDay, formatPaise } from "@/lib/format";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";

const loadOrders = (cursor?: string) =>
  settle(api.GET("/api/v1/orders", { params: { query: { cursor } } }));
const loadNewest = () => loadOrders();

export function OrdersScreen() {
  const t = useTranslations("orders.list");
  const { result, reload } = useLoaded(loadNewest);
  return (
    <>
      <PageTitle title={t("title")} backTo="/" />
      <main className="flex-1 scroll-quiet px-5 pb-27">
        {result === null && <Loading />}
        {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
        {result?.ok && (
          <OrderList newest={result.data.items} firstCursor={result.data.next_cursor} />
        )}
        <LogOut />
      </main>
    </>
  );
}

function OrderList({ newest, firstCursor }: { newest: Order[]; firstCursor: string | null }) {
  const t = useTranslations("orders");
  const locale = useLocale();
  const [older, setOlder] = useState<Order[]>([]);
  const [cursor, setCursor] = useState(firstCursor);
  const [problem, setProblem] = useState<Problem | null>(null);

  async function showMore(from: string) {
    const page = await loadOrders(from);
    setProblem(page.ok ? null : page.problem);
    if (!page.ok) return;
    setOlder((orders) => [...orders, ...page.data.items]);
    setCursor(page.data.next_cursor);
  }

  if (newest.length === 0) return <p className="py-10 text-lg font-semibold">{t("list.empty")}</p>;
  return (
    <>
      <ul>
        {[...newest, ...older].map((order) => (
          <li key={order.id} className="border-b border-sand">
            <Link
              href={`/orders/${order.id}`}
              className="flex items-center justify-between gap-3 py-4"
            >
              <span className="flex min-w-0 flex-col">
                <span className="text-lg leading-snug font-bold">
                  {formatDay(order.delivery_date, locale)}
                </span>
                <span className="text-sm text-muted">
                  {order.order_number} · {t(`status.${order.status}`)}
                </span>
              </span>
              <span className="flex shrink-0 items-center gap-2 text-[17px] font-bold">
                {formatPaise(order.total_paise)}
                <ArrowRight />
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <Notice problem={problem} />
      {newest.some(({ status }) => status === "delivered" || status === "partially_delivered") && (
        <OrderAgain />
      )}
      {cursor && (
        <button type="button" onClick={() => showMore(cursor)} className={outlinePill("mt-4")}>
          {t("list.more")}
        </button>
      )}
    </>
  );
}

function OrderAgain() {
  const t = useTranslations("cart.review");
  const router = useRouter();
  const { reload } = useCart();
  const { run, problem, isBusy } = useAction();
  return (
    <>
      <button
        type="button"
        disabled={isBusy}
        onClick={() =>
          run(
            () => settle(api.POST("/api/v1/cart/reorder-last")),
            () => {
              void reload();
              router.push("/cart");
            },
          )
        }
        className={outlinePill("mt-4")}
      >
        {t("again")}
      </button>
      <Notice problem={problem} />
    </>
  );
}
