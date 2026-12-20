"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, Fragment, useCallback, useState } from "react";
import { Card } from "@/components/admin/card";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { AdminOrder } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";

/** The other answer to "what instead?". Nothing is chosen until the admin says one or the other. */
const REFUND = "refund";

/** For an order being packed: say what was short, then that it is packed. */
export function Packing({ detail, onChanged }: { detail: AdminOrder; onChanged: () => void }) {
  const t = useTranslations("admin.order");
  const locale = useLocale();
  const { run, problem, isBusy } = useAction();
  const [isShort, setIsShort] = useState(false);
  const [packed, setPacked] = useState<Record<string, number>>({});
  const [substitutes, setSubstitutes] = useState<Record<string, string>>({});
  const path = { params: { path: { order_id: detail.order.id } } };
  const fewer = detail.order.items.filter(
    (item) => (packed[item.id] ?? item.final_qty) < item.final_qty,
  );

  const isUndecided = fewer.some(
    (item) => item.substitution_pref === "replace_similar" && !substitutes[item.id],
  );

  async function saveShort(event: FormEvent) {
    event.preventDefault();
    const items = fewer.map((item) => ({
      item_id: item.id,
      packed_qty: packed[item.id] ?? 0,
      substitute_variant_id: substitutes[item.id] === REFUND ? null : substitutes[item.id],
    }));
    await run(
      () =>
        settle(
          api.POST("/api/v1/admin/orders/{order_id}/short-items", { ...path, body: { items } }),
        ),
      () => {
        setPacked({});
        setSubstitutes({});
        setIsShort(false);
        onChanged();
      },
    );
  }

  return (
    <Card title={t("items")}>
      {isShort ? (
        <form onSubmit={saveShort} className="flex flex-col gap-3">
          <p className="text-sm text-muted">{t("shortHint")}</p>
          {detail.order.items
            .filter((item) => item.final_qty > 0)
            .map((item) => (
              <Fragment key={item.id}>
                <SelectField
                  label={t("packedQty", { name: nameOf(item, locale) })}
                  value={packed[item.id] ?? item.final_qty}
                  onChange={(event) =>
                    setPacked({ ...packed, [item.id]: Number(event.target.value) })
                  }
                >
                  {Array.from({ length: item.final_qty + 1 }, (_, qty) => (
                    <option key={qty}>{qty}</option>
                  )).toReversed()}
                </SelectField>
                {fewer.includes(item) && (
                  <SubstituteField
                    orderId={detail.order.id}
                    item={item}
                    missing={item.final_qty - (packed[item.id] ?? 0)}
                    value={substitutes[item.id] ?? ""}
                    onChange={(pack) => setSubstitutes({ ...substitutes, [item.id]: pack })}
                  />
                )}
              </Fragment>
            ))}
          <button
            type="submit"
            disabled={isBusy || fewer.length === 0 || isUndecided}
            className={outlinePill()}
          >
            {t("shortSave")}
          </button>
        </form>
      ) : (
        <button type="button" onClick={() => setIsShort(true)} className={textLink()}>
          {t("short")}
        </button>
      )}
      <button
        type="button"
        disabled={isBusy || fewer.length > 0}
        onClick={() =>
          run(() => settle(api.POST("/api/v1/admin/orders/{order_id}/pack", path)), onChanged)
        }
        className={outlinePill("mt-3")}
      >
        {t("pack")}
      </button>
      <Notice problem={problem} />
    </Card>
  );
}

/** What to send in place of the missing ones, when the customer asked for that. */
function SubstituteField({
  orderId,
  item,
  missing,
  value,
  onChange,
}: {
  orderId: string;
  item: AdminOrder["order"]["items"][number];
  missing: number;
  value: string;
  onChange: (variantId: string) => void;
}) {
  const t = useTranslations("admin.order");
  const locale = useLocale();
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/admin/orders/{order_id}/items/{item_id}/substitutes", {
          params: { path: { order_id: orderId, item_id: item.id } },
        }),
      ),
    [orderId, item.id],
  );
  const { result } = useLoaded(load);
  if (item.substitution_pref === "refund") {
    return <p className="text-sm text-muted">{t("wantsRefund")}</p>;
  }
  const found = result?.ok ? result.data : [];
  return (
    <div className="flex flex-col gap-1">
      <SelectField
        label={t("substitute", { name: nameOf(item, locale) })}
        value={value}
        disabled={result === null}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="" disabled>
          {t("substituteChoose")}
        </option>
        {found.map((pack) => (
          <option
            key={pack.variant_id}
            value={pack.variant_id}
            disabled={pack.available_qty < missing}
          >
            {nameOf(pack, locale)}, {packOf(pack, locale)} · {formatPaise(pack.price_paise)} ·{" "}
            {t("inStock", { count: pack.available_qty })}
          </option>
        ))}
        <option value={REFUND}>{t("substituteNone")}</option>
      </SelectField>
      {result?.ok && found.length === 0 && (
        <p className="text-sm text-muted">{t("noSubstitutes")}</p>
      )}
      <Notice problem={result && !result.ok ? result.problem : null} />
    </div>
  );
}
