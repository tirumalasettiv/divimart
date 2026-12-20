"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { MAX_QTY, useCart } from "@/components/cart/cart-provider";
import { PaymentChoice } from "@/components/checkout/payment-choice";
import { PageTitle } from "@/components/layout/page-title";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { Address, StandingOrder, StandingOrderInput } from "@/lib/api/types";
import { formatDay, formatDayTime, formatPaise } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";
import { useNow } from "@/lib/use-now";

type Weekly = { standing: StandingOrder | null; addresses: Address[] };

async function loadWeekly(): Promise<Result<Weekly>> {
  const [standing, addresses] = await Promise.all([
    settle(api.GET("/api/v1/standing-order")),
    settle(api.GET("/api/v1/me/addresses")),
  ]);
  if (!standing.ok) return standing;
  if (!addresses.ok) return addresses;
  return { ok: true, data: { standing: standing.data, addresses: addresses.data } };
}

const save = (body: StandingOrderInput) => settle(api.PUT("/api/v1/standing-order", { body }));

/** A basket that the API orders by itself, a day before every cutoff. */
export function WeeklyOrderScreen() {
  const t = useTranslations("orders.weekly");
  const { result, reload } = useLoaded(loadWeekly);
  return (
    <>
      <PageTitle title={t("title")} backTo="/account" />
      <main className="flex-1 scroll-quiet px-5 pt-4 pb-6">
        {result === null && <Loading />}
        {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
        {result?.ok &&
          (result.data.standing ? (
            <Basket
              standing={result.data.standing}
              addresses={result.data.addresses}
              onChanged={reload}
            />
          ) : (
            <NoBasket address={result.data.addresses[0]} onChanged={reload} />
          ))}
      </main>
    </>
  );
}

function NoBasket({ address, onChanged }: { address?: Address; onChanged: () => void }) {
  const t = useTranslations("orders.weekly");
  const { quantities, itemCount } = useCart();
  const { run, problem, isBusy } = useAction();
  return (
    <div className="flex flex-col gap-4">
      <p className="text-[15px]">{t("intro")}</p>
      {itemCount === 0 && (
        <Link href="/" className={outlinePill()}>
          {t("fillCart")}
        </Link>
      )}
      {itemCount > 0 && !address && (
        <Link href="/checkout/address" className={outlinePill()}>
          {t("addAddress")}
        </Link>
      )}
      {itemCount > 0 && address && (
        <button
          type="button"
          disabled={isBusy}
          onClick={() =>
            run(
              () =>
                save({
                  items: Object.entries(quantities).map(([variant_id, qty]) => ({
                    variant_id,
                    qty,
                  })),
                  address_id: address.id,
                  pay_all_online: true,
                }),
              onChanged,
            )
          }
          className={outlinePill()}
        >
          {t("useCart")}
        </button>
      )}
      <Notice problem={problem} />
    </div>
  );
}

function Basket({
  standing,
  addresses,
  onChanged,
}: {
  standing: StandingOrder;
  addresses: Address[];
  onChanged: () => Promise<void>;
}) {
  const t = useTranslations();
  const locale = useLocale();
  const { run, problem, isBusy } = useAction();
  const { cart, options } = standing.quote;
  // Shown from the tap until the API's answer is on the screen, so no choice seems ignored.
  const [wanted, setWanted] = useState<StandingOrderInput | null>(null);
  const current: StandingOrderInput = wanted ?? {
    items: [...cart.lines, ...standing.off_sale].map(({ variant_id, qty }) => ({
      variant_id,
      qty,
    })),
    address_id: standing.address_id,
    pay_all_online: standing.pay_all_online,
  };
  const choice =
    options.find((option) => option.pay_all_online === current.pay_all_online) ?? options[0];
  const hasAddress = addresses.some(({ id }) => id === current.address_id);

  const qtyOf = (variantId: string) =>
    current.items.find((item) => item.variant_id === variantId)?.qty ?? 0;

  async function change(changes: Partial<StandingOrderInput>) {
    const next = { ...current, ...changes };
    setWanted(next);
    if (await run(() => save(next))) await onChanged();
    setWanted(null);
  }
  const stop = () => void run(() => settle(api.DELETE("/api/v1/standing-order")), onChanged);

  function setQty(variantId: string, qty: number) {
    const items = current.items
      .map((item) => (item.variant_id === variantId ? { ...item, qty } : item))
      .filter((item) => item.qty > 0);
    if (items.length === 0) stop();
    else void change({ items });
  }

  return (
    <div className="flex flex-col gap-4">
      <ThisWeek standing={standing} onChanged={onChanged} />
      <ul className="border-t border-ink">
        {cart.lines.map((line) => (
          <li key={line.variant_id} className="flex items-end gap-3 border-b border-sand py-3">
            <span className="min-w-0 flex-1">
              <span className="block text-lg leading-snug font-bold">{nameOf(line, locale)}</span>
              <span className="text-sm text-muted">
                {packOf(line, locale)} · {formatPaise(line.unit_price_paise)}
              </span>
            </span>
            <span className="w-24 shrink-0">
              <SelectField
                label={t("orders.weekly.qty")}
                aria-label={t("orders.weekly.qtyOf", { name: nameOf(line, locale) })}
                value={qtyOf(line.variant_id)}
                disabled={isBusy}
                onChange={(event) => setQty(line.variant_id, Number(event.target.value))}
              >
                {Array.from({ length: MAX_QTY + 1 }, (_, qty) => (
                  <option key={qty} value={qty}>
                    {qty || t("orders.weekly.remove")}
                  </option>
                ))}
              </SelectField>
            </span>
          </li>
        ))}
        {standing.off_sale.map((item) => (
          <li
            key={item.variant_id}
            className="flex items-center justify-between gap-3 border-b border-sand py-3"
          >
            <span className="min-w-0">
              <span className="block text-lg leading-snug font-bold text-muted">
                {item.qty} × {nameOf(item, locale)}
              </span>
              <span className="text-sm text-muted">
                {packOf(item, locale)} · {t("orders.weekly.offSale")}
              </span>
            </span>
            <button
              type="button"
              disabled={isBusy}
              aria-label={t("orders.weekly.removeItem", { name: nameOf(item, locale) })}
              onClick={() => setQty(item.variant_id, 0)}
              className={textLink("min-w-11 shrink-0")}
            >
              {t("orders.weekly.remove")}
            </button>
          </li>
        ))}
      </ul>
      <p className="flex justify-between text-[17px] font-semibold">
        <span>{t("orders.weekly.about")}</span>
        <span>{formatPaise(cart.total_paise)}</span>
      </p>
      <p className="text-sm text-muted">{t("orders.weekly.priceHint")}</p>
      <SelectField
        label={t("orders.weekly.address")}
        value={hasAddress ? current.address_id : ""}
        disabled={isBusy}
        onChange={(event) => change({ address_id: event.target.value })}
      >
        {!hasAddress && (
          <option value="" disabled>
            {t("orders.weekly.chooseAddress")}
          </option>
        )}
        {addresses.map((address) => (
          <option key={address.id} value={address.id}>
            {address.recipient_name}, {address.line1}, {villageOf(address.area, locale)}
          </option>
        ))}
      </SelectField>
      {choice && (
        <PaymentChoice
          options={options}
          hasOnlineItems={cart.online_subtotal_paise > 0}
          hasCodItems={cart.cod_subtotal_paise > 0}
          chosen={choice}
          onChoose={(pay_all_online) => change({ pay_all_online })}
        />
      )}
      {choice && choice.online_payable_paise > 0 && (
        <p className="text-sm text-muted">{t("orders.weekly.payHint")}</p>
      )}
      <Notice problem={problem} />
      <button type="button" disabled={isBusy} onClick={stop} className={textLink("text-muted")}>
        {t("orders.weekly.stop")}
      </button>
    </div>
  );
}

function ThisWeek({ standing, onChanged }: { standing: StandingOrder; onChanged: () => void }) {
  const t = useTranslations("orders.weekly");
  const locale = useLocale();
  const now = useNow(60);
  const { run, problem, isBusy } = useAction();
  const { week } = standing;
  const canSkip =
    now !== null &&
    now < Date.parse(standing.places_at) &&
    (week === "planned" || week === "skipped");
  return (
    <section className="rounded-[22px] border border-sand-soft bg-white p-4">
      <h2 className="text-lg font-bold">
        {t("delivery", { day: formatDay(standing.delivery_date, locale) })}
      </h2>
      <p role="status" className="text-[15px] text-muted">
        {t(`week.${week}`, { when: formatDayTime(standing.places_at, locale) })}
      </p>
      {week === "placed" && (
        <Link href="/orders" className={textLink()}>
          {t("seeOrder")}
        </Link>
      )}
      {canSkip && (
        <button
          type="button"
          disabled={isBusy}
          onClick={() =>
            run(
              () =>
                settle(
                  api.PUT("/api/v1/standing-order/skip", {
                    body: { is_skipped: week === "planned" },
                  }),
                ),
              onChanged,
            )
          }
          className={textLink()}
        >
          {t(week === "planned" ? "skip" : "unskip")}
        </button>
      )}
      <Notice problem={problem} />
    </section>
  );
}
