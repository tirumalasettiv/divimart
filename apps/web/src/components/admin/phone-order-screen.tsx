"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useState } from "react";
import { Card, Line } from "@/components/admin/card";
import { useSearch } from "@/components/shop/use-search";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { CustomerDetail, PaymentOption, Product, Quote, Variant } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useIntentKey } from "@/lib/use-intent-key";
import { useLoaded } from "@/lib/use-loaded";

const QUANTITIES = Array.from({ length: 20 }, (_, index) => index + 1);

type OrderLine = { product: Product; variant: Variant; qty: number };

export function PhoneOrderScreen({ customerId }: { customerId: string }) {
  const t = useTranslations("admin.phone");
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/admin/customers/{customer_id}", {
          params: { path: { customer_id: customerId } },
        }),
      ),
    [customerId],
  );
  const { result, reload } = useLoaded(load);
  return (
    <>
      <Link href={`/admin/customers/${customerId}`} className={textLink()}>
        {t("back")}
      </Link>
      {result === null && <Loading />}
      {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
      {result?.ok && <OrderForm customer={result.data} />}
    </>
  );
}

function OrderForm({ customer }: { customer: CustomerDetail }) {
  const t = useTranslations("admin.phone");
  const locale = useLocale();
  const router = useRouter();
  const intentKey = useIntentKey();
  const search = useSearch();
  const { run, problem, isBusy } = useAction();
  const [lines, setLines] = useState<OrderLine[]>([]);
  const [addressId, setAddressId] = useState(customer.addresses[0]?.id ?? "");
  // Asked for again after every change, so what is shown is always what will be charged.
  const [quote, setQuote] = useState<Quote | null>(null);
  const [choice, setChoice] = useState<PaymentOption | null>(null);
  const items = lines.map(({ variant, qty }) => ({ variant_id: variant.id, qty }));
  const path = { customer_id: customer.id };

  function change(next: OrderLine[]) {
    setLines(next);
    setQuote(null);
  }

  const check = () =>
    run(
      () =>
        settle(
          api.POST("/api/v1/admin/customers/{customer_id}/quote", {
            params: { path },
            body: { items },
          }),
        ),
      (data) => {
        setQuote(data);
        setChoice(data.options[0] ?? null);
      },
    );

  async function place(event: FormEvent) {
    event.preventDefault();
    if (!choice) return;
    const body = { items, address_id: addressId, pay_all_online: choice.pay_all_online };
    await run(
      () =>
        settle(
          api.POST("/api/v1/admin/customers/{customer_id}/orders", {
            params: { path, header: { "Idempotency-Key": intentKey(body) } },
            body,
          }),
        ),
      (order) => router.replace(`/admin/orders/${order.id}`),
    );
  }

  const name = customer.addresses[0]?.recipient_name ?? customer.mobile_masked;
  const describe = (option: PaymentOption) => {
    const amounts = {
      online: formatPaise(option.online_payable_paise),
      cod: formatPaise(option.cod_payable_paise),
    };
    if (option.pay_all_online) return t("payAll", amounts);
    return t(option.online_payable_paise ? "paySplit" : "payCod", amounts);
  };

  return (
    <form onSubmit={place} className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold tracking-tight">{t("title", { name })}</h1>
      {customer.addresses.length === 0 && <p>{t("noAddress")}</p>}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title={t("find")}>
          <TextField
            label={t("find")}
            autoComplete="off"
            maxLength={60}
            value={search.typed}
            onChange={(event) => search.setTyped(event.target.value)}
          />
          <Notice problem={search.result && !search.result.ok ? search.result.problem : null} />
          <ul className="divide-y divide-sand">
            {(search.result?.ok ? search.result.data : []).flatMap((product) =>
              product.variants.map((variant) => {
                const label = `${nameOf(product, locale)}, ${packOf({ ...variant, note_en: null, note_te: null }, locale)}`;
                const isAdded = lines.some((line) => line.variant.id === variant.id);
                return (
                  <li key={variant.id} className="flex items-center justify-between gap-3">
                    <span>
                      {label} · {formatPaise(variant.price_paise)}
                    </span>
                    <button
                      type="button"
                      aria-label={t("add", { name: label })}
                      disabled={isAdded || !variant.in_stock}
                      onClick={() => change([...lines, { product, variant, qty: 1 }])}
                      className={textLink("min-w-11 text-xl disabled:opacity-30")}
                    >
                      +
                    </button>
                  </li>
                );
              }),
            )}
          </ul>
        </Card>
        <Card title={t("items")}>
          {lines.length === 0 && <p className="text-muted">{t("empty")}</p>}
          {lines.map(({ product, variant, qty }) => (
            <SelectField
              key={variant.id}
              label={t("qty", {
                name: `${nameOf(product, locale)}, ${packOf(variant, locale)}`,
              })}
              value={qty}
              onChange={(event) => {
                const wanted = Number(event.target.value);
                change(
                  lines.flatMap((line) =>
                    line.variant.id !== variant.id ? line : wanted ? { ...line, qty: wanted } : [],
                  ),
                );
              }}
            >
              {[0, ...QUANTITIES].map((value) => (
                <option key={value}>{value}</option>
              ))}
            </SelectField>
          ))}
          {customer.addresses.length > 0 && (
            <div className="pt-4">
              <SelectField
                label={t("address")}
                value={addressId}
                onChange={(event) => setAddressId(event.target.value)}
              >
                {customer.addresses.map((address) => (
                  <option key={address.id} value={address.id}>
                    {address.recipient_name}, {address.line1}, {villageOf(address.area, locale)}
                  </option>
                ))}
              </SelectField>
            </div>
          )}
          {!quote && (
            <button
              type="button"
              disabled={isBusy || lines.length === 0 || !addressId}
              onClick={check}
              className={outlinePill("mt-4")}
            >
              {t("check")}
            </button>
          )}
          {quote && (
            <div className="pt-4">
              <dl>
                <Line label={t("total")}>
                  <strong>{formatPaise(quote.cart.total_paise)}</strong>
                </Line>
              </dl>
              {quote.options.map((option) => (
                <label
                  key={String(option.pay_all_online)}
                  className="flex min-h-11 items-center gap-3"
                >
                  <input
                    type="radio"
                    name="payment"
                    checked={option === choice}
                    onChange={() => setChoice(option)}
                    className="size-5 accent-brand"
                  />
                  {describe(option)}
                </label>
              ))}
              {Boolean(choice?.online_payable_paise) && (
                <p className="text-sm text-muted">{t("linkHint")}</p>
              )}
              <button type="submit" disabled={isBusy || !choice} className={outlinePill("mt-3")}>
                {t("place")}
              </button>
            </div>
          )}
          <Notice problem={problem} />
        </Card>
      </div>
    </form>
  );
}
