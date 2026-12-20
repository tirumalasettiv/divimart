"use client";

import { useTranslations } from "next-intl";
import { CartGroups } from "@/components/cart/cart-groups";
import { useCart } from "@/components/cart/cart-provider";
import { FreeDeliveryPill } from "@/components/cart/free-delivery";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { primaryPill } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Link } from "@/i18n/navigation";
import type { Cart } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";

export function CartSheet({
  cart,
  deliveryDay,
  onClose,
}: {
  cart: Cart;
  deliveryDay: string;
  onClose: () => void;
}) {
  const t = useTranslations();
  const { itemCount, problem } = useCart();
  const items = t("common.count.items", { count: itemCount });
  const fee = cart.delivery_fee_paise;
  return (
    <Sheet
      title={t("cart.review.title")}
      subtitle={t("cart.review.delivery", { items, day: deliveryDay })}
      onClose={onClose}
    >
      <FreeDeliveryPill cart={cart} />
      <Notice problem={problem} />
      <div className="min-h-0 flex-1 scroll-quiet pt-1.5">
        <CartGroups cart={cart} />
      </div>
      <div className="flex items-baseline justify-between px-0.5 pt-3.5 pb-3">
        <span className="text-sm text-muted">
          {t("cart.review.totalWithFee", {
            fee: fee === 0 ? t("common.money.free") : formatPaise(fee),
          })}
        </span>
        <span className="text-[22px] font-bold tracking-tight">
          {formatPaise(cart.total_paise)}
        </span>
      </div>
      <Link href="/checkout" className={primaryPill()}>
        {t("cart.review.checkout")}
        <ArrowCircle />
      </Link>
    </Sheet>
  );
}
