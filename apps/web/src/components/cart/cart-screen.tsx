"use client";

import { useTranslations } from "next-intl";
import { CartGroups } from "@/components/cart/cart-groups";
import { useCart } from "@/components/cart/cart-provider";
import { FreeDeliveryLine } from "@/components/cart/free-delivery";
import { PageTitle } from "@/components/layout/page-title";
import { textLink } from "@/components/ui/button-class";
import { ArrowRight } from "@/components/ui/icons";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Link } from "@/i18n/navigation";
import { formatPaise } from "@/lib/format";

export function CartScreen({ deliveryDay }: { deliveryDay: string | null }) {
  const t = useTranslations();
  const { cart, itemCount, problem, reload } = useCart();
  const items = t("common.count.items", { count: itemCount });

  return (
    <>
      <PageTitle
        title={t("cart.review.title")}
        subtitle={deliveryDay ? t("cart.review.delivery", { items, day: deliveryDay }) : undefined}
        backTo="/"
      />
      <main className="flex-1 scroll-quiet px-5 pt-1 pb-6">
        {cart === null && !problem && <Loading />}
        {cart === null && problem && <LoadError message={problem.title} onRetry={reload} />}
        {cart && <Notice problem={problem} />}
        {cart && itemCount === 0 && (
          <div className="flex flex-col items-start py-10">
            <p className="text-lg font-semibold">{t("cart.review.empty")}</p>
            <Link href="/" className={textLink("text-base")}>
              {t("cart.review.browse")}
            </Link>
          </div>
        )}
        {cart && itemCount > 0 && (
          <>
            <FreeDeliveryLine cart={cart} />
            <CartGroups cart={cart} />
            <dl className="flex flex-col gap-1.5 px-1 pt-1 pb-3 text-sm">
              <div className="flex justify-between">
                <dt className="text-muted">{t("cart.review.items")}</dt>
                <dd>{formatPaise(cart.subtotal_paise)}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted">
                  {t("cart.review.fee")}{" "}
                  <span className="text-xs">
                    {t("cart.review.feeRule", {
                      from: formatPaise(cart.free_delivery_from_paise),
                      percent: cart.delivery_fee_percent,
                    })}
                  </span>
                </dt>
                <dd>
                  {cart.delivery_fee_paise === 0
                    ? t("common.money.free")
                    : formatPaise(cart.delivery_fee_paise)}
                </dd>
              </div>
            </dl>
            <Link href="/weekly-order" className={textLink()}>
              {t("cart.review.weekly")}
            </Link>
          </>
        )}
      </main>
      {cart && itemCount > 0 && (
        <div className="shrink-0 px-4 pt-2.5 pb-4">
          <div className="flex h-16 items-center justify-between rounded-full bg-ink pr-1.5 pl-6 shadow-bar">
            <span className="flex flex-col leading-tight">
              <span className="text-xs text-parchment">{t("cart.review.total")}</span>
              <span className="text-xl font-bold tracking-tight text-white">
                {formatPaise(cart.total_paise)}
              </span>
            </span>
            <Link
              href="/checkout"
              className="flex h-13 items-center gap-2 rounded-full bg-mango px-5 text-base font-bold text-ink"
            >
              {t("cart.review.checkout")}
              <ArrowRight />
            </Link>
          </div>
        </div>
      )}
    </>
  );
}
