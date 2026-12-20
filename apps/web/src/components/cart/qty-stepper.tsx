"use client";

import { useTranslations } from "next-intl";
import { MAX_QTY, useCart } from "@/components/cart/cart-provider";

const BUTTON = "h-11 w-9 shrink-0 text-xl font-bold disabled:opacity-40";

export function QtyStepper({ variantId, name }: { variantId: string; name: string }) {
  const t = useTranslations("shop.stepper");
  const { quantities, setQty } = useCart();
  const qty = quantities[variantId] ?? 0;
  return (
    <div className="flex h-11 w-24 shrink-0 items-center justify-between rounded-full bg-brand text-white">
      <button
        type="button"
        aria-label={t("remove", { name })}
        onClick={() => setQty(variantId, qty - 1)}
        className={BUTTON}
      >
        −
      </button>
      <span aria-live="polite" className="text-base font-bold tabular-nums">
        {qty}
      </span>
      <button
        type="button"
        aria-label={t("add", { name })}
        disabled={qty >= MAX_QTY}
        onClick={() => setQty(variantId, qty + 1)}
        className={BUTTON}
      >
        +
      </button>
    </div>
  );
}
