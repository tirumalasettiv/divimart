"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCart } from "@/components/cart/cart-provider";
import { QtyStepper } from "@/components/cart/qty-stepper";
import type { Cart, CartLine } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";

/** The cart in two cards: what may be paid for at the door, and what is paid online. */
export function CartGroups({ cart }: { cart: Cart }) {
  const t = useTranslations("cart.review");
  const { quantities } = useCart();
  // A line set to zero disappears at once, before the server has answered.
  const lines = cart.lines.filter((line) => quantities[line.variant_id]);
  const cod = lines.filter((line) => line.cod_eligible);
  const online = lines.filter((line) => !line.cod_eligible);
  return (
    <>
      {cod.length > 0 && (
        <Group
          title={t("codTitle")}
          hint={t("codHint")}
          badge={t("codBadge")}
          badgeClass="bg-leaf-soft text-leaf"
          subtotal={cart.cod_subtotal_paise}
          lines={cod}
        />
      )}
      {online.length > 0 && (
        <Group
          title={t("onlineTitle")}
          hint={t("onlineHint")}
          badge={t("onlineBadge")}
          badgeClass="bg-mango-soft text-ink"
          subtotal={cart.online_subtotal_paise}
          lines={online}
        />
      )}
    </>
  );
}

function Group(props: {
  title: string;
  hint: string;
  badge: string;
  badgeClass: string;
  subtotal: number;
  lines: CartLine[];
}) {
  return (
    <section
      aria-label={props.title}
      className="mb-3 flex flex-col rounded-[22px] border border-sand-soft bg-white px-3.5 pt-3 pb-1"
    >
      <div className="flex items-center justify-between gap-2 pb-2">
        <div className="leading-tight">
          <h2 className="text-[15px] font-bold">{props.title}</h2>
          <p className="text-xs text-muted">{props.hint}</p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <span
            className={cn("rounded-full px-2.5 py-[3px] text-[11px] font-bold", props.badgeClass)}
          >
            {props.badge}
          </span>
          <span className="text-[15px] font-bold">{formatPaise(props.subtotal)}</span>
        </div>
      </div>
      <ul>
        {props.lines.map((line) => (
          <Line key={line.variant_id} line={line} />
        ))}
      </ul>
    </section>
  );
}

function Line({ line }: { line: CartLine }) {
  const t = useTranslations("cart.review");
  const locale = useLocale();
  const name = nameOf(line, locale);
  return (
    <li className="flex items-center gap-2.5 border-t border-sand-soft py-2.5">
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-lg leading-snug font-bold">{name}</span>
        <span className="text-sm text-muted">{packOf(line, locale)}</span>
        {line.previous_price_paise !== null && (
          <span className="text-xs font-semibold text-brand">
            {t("priceChanged", { was: formatPaise(line.previous_price_paise) })}
          </span>
        )}
        {line.available_qty < line.qty && (
          <span className="text-xs font-semibold text-brand">
            {t("fewLeft", { count: line.available_qty })}
          </span>
        )}
      </div>
      <QtyStepper variantId={line.variant_id} name={name} />
      <span className="min-w-14 text-right text-[15px] font-semibold tabular-nums">
        {formatPaise(line.line_total_paise)}
      </span>
    </li>
  );
}
