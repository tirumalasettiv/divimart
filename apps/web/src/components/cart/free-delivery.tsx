import { useTranslations } from "next-intl";
import type { Cart } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";

function progress(cart: Cart): string {
  return `${Math.min(100, (cart.subtotal_paise / cart.free_delivery_from_paise) * 100)}%`;
}

export function FreeDeliveryLine({ cart }: { cart: Cart }) {
  const t = useTranslations("cart.review");
  if (cart.free_delivery_gap_paise === 0) {
    return <p className="pt-1.5 pb-4 text-sm font-semibold text-brand">{t("free")}</p>;
  }
  return (
    <div className="flex flex-col gap-2 pt-1.5 pb-4">
      <p className="text-sm">
        {t("toFree", { amount: formatPaise(cart.free_delivery_gap_paise) })}
      </p>
      <div className="h-[3px] bg-sand">
        <div className="h-full bg-brand" style={{ width: progress(cart) }} />
      </div>
    </div>
  );
}

export function FreeDeliveryPill({ cart }: { cart: Cart }) {
  const t = useTranslations("cart.review");
  if (cart.free_delivery_gap_paise === 0) {
    return (
      <p className="my-1 self-start rounded-full bg-leaf-soft px-3 py-1.5 text-[13px] font-bold text-leaf">
        {t("freeShort")}
      </p>
    );
  }
  return (
    <div className="my-1 flex items-center gap-2.5 rounded-full bg-cream px-3.5 py-1.5">
      <span className="text-[13px] font-semibold whitespace-nowrap">
        {t("toFreeShort", { amount: formatPaise(cart.free_delivery_gap_paise) })}
      </span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-sand">
        <div className="h-full bg-brand" style={{ width: progress(cart) }} />
      </div>
    </div>
  );
}
