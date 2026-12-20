"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCart } from "@/components/cart/cart-provider";
import { QtyStepper } from "@/components/cart/qty-stepper";
import { Plus } from "@/components/ui/icons";
import type { Product, Variant } from "@/lib/api/types";
import { nameOf, packOf } from "@/lib/local-text";

export function AddControl({ product, variant }: { product: Product; variant: Variant }) {
  const t = useTranslations("shop.list");
  const locale = useLocale();
  const { cart, quantities, setQty } = useCart();
  const pack = packOf({ ...variant, note_en: null, note_te: null }, locale);
  const fullName = `${nameOf(product, locale)}, ${pack}`;

  if (quantities[variant.id]) return <QtyStepper variantId={variant.id} name={fullName} />;
  if (!variant.in_stock) {
    return (
      <span className="flex h-11 items-center text-sm font-semibold text-faint">
        {t("soldOut")}
      </span>
    );
  }
  return (
    <button
      type="button"
      aria-label={t("addLabel", { name: fullName })}
      // Until the saved cart has loaded, adding one item would replace everything in it.
      disabled={cart === null}
      onClick={() => setQty(variant.id, 1)}
      className="flex h-11 w-24 shrink-0 items-center justify-center gap-1 rounded-full border-[1.5px] border-brand bg-white text-[15px] font-bold tracking-wide text-brand"
    >
      {t("add")}
      <Plus />
    </button>
  );
}
