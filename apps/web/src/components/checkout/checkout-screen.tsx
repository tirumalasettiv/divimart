"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useCart } from "@/components/cart/cart-provider";
import { AddressBook } from "@/components/checkout/address-book";
import { PaymentChoice } from "@/components/checkout/payment-choice";
import { SubstitutionChoice, type Wishes } from "@/components/checkout/substitution-choice";
import { usePayment } from "@/components/checkout/use-payment";
import { PageTitle } from "@/components/layout/page-title";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { primaryPill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, type Result, settle } from "@/lib/api/result";
import type { Address, Quote } from "@/lib/api/types";
import { formatDay, formatPaise, formatWeekday } from "@/lib/format";
import { villageOf } from "@/lib/local-text";
import { useIntentKey } from "@/lib/use-intent-key";
import { useLoaded } from "@/lib/use-loaded";

type Checkout = { quote: Quote; addresses: Address[] };

async function loadCheckout(): Promise<Result<Checkout>> {
  const [quote, addresses] = await Promise.all([
    settle(api.POST("/api/v1/checkout/quote")),
    settle(api.GET("/api/v1/me/addresses")),
  ]);
  if (!quote.ok) return quote;
  if (!addresses.ok) return addresses;
  return { ok: true, data: { quote: quote.data, addresses: addresses.data } };
}

export function CheckoutScreen({ deliveryDate }: { deliveryDate: string | null }) {
  const t = useTranslations("checkout.page");
  const { result, reload } = useLoaded(loadCheckout);
  return (
    <>
      <PageTitle title={t("title")} subtitle={t("subtitle")} backTo="/cart" />
      {result === null && (
        <main className="flex-1 px-5">
          <Loading />
        </main>
      )}
      {result && !result.ok && (
        <main className="flex-1 px-5">
          <LoadError message={result.problem.title} onRetry={reload} />
        </main>
      )}
      {result?.ok && (
        <CheckoutForm checkout={result.data} deliveryDate={deliveryDate} onStale={reload} />
      )}
    </>
  );
}

function CheckoutForm({
  checkout: { quote, addresses },
  deliveryDate,
  onStale,
}: {
  checkout: Checkout;
  deliveryDate: string | null;
  onStale: () => Promise<void>;
}) {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const { reload: reloadCart } = useCart();
  const keyFor = useIntentKey();
  const payment = usePayment((orderId) => router.replace(`/orders/${orderId}`));
  const [payAllOnline, setPayAllOnline] = useState(true);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [isChoosing, setIsChoosing] = useState(false);
  const [wishes, setWishes] = useState<Wishes>({});

  const { cart, options } = quote;
  const address = addresses[0];
  const choice = options.find((option) => option.pay_all_online === payAllOnline) ?? options[0];
  const weekday = deliveryDate ? formatWeekday(deliveryDate, locale) : "";

  if (cart.lines.length === 0 || !choice) {
    return (
      <main className="flex flex-1 flex-col items-start px-5 py-10">
        <p className="text-lg font-semibold">
          {t(cart.lines.length === 0 ? "cart.review.empty" : "checkout.page.onlineOff")}
        </p>
        <Link href="/" className={textLink("text-base")}>
          {t("cart.review.browse")}
        </Link>
      </main>
    );
  }

  async function placeOrder(addressId: string, isAllOnline: boolean) {
    setIsBusy(true);
    setProblem(null);
    const body = {
      address_id: addressId,
      pay_all_online: isAllOnline,
      substitutions: cart.lines.map(({ variant_id }) => ({
        variant_id,
        pref: wishes[variant_id] ?? quote.substitution_default,
      })),
    };
    const placed = await settle(
      api.POST("/api/v1/orders", {
        body,
        params: { header: { "Idempotency-Key": keyFor(body) } },
      }),
    );
    if (!placed.ok) {
      setProblem(placed.problem);
      // Prices, stock or the choices may have moved, so show what is true now.
      if (placed.problem.status === 409) await onStale();
      setIsBusy(false);
      return;
    }
    void reloadCart();
    if (placed.data.online_payable_paise === 0) {
      router.replace(`/orders/${placed.data.id}/confirmed`);
      return;
    }
    // The order is safe from here on. If paying cannot start, its own page offers it again.
    if (await payment.start(placed.data.id)) router.replace(`/orders/${placed.data.id}`);
  }

  return (
    <>
      <main className="flex-1 scroll-quiet px-5 pb-6">
        <div className="flex justify-between gap-3 border-b border-sand py-3.5">
          <div className="flex min-w-0 flex-col gap-0.5">
            <h2 className="text-xs font-semibold tracking-[0.1em] text-muted">
              {t("checkout.page.deliverTo")}
            </h2>
            {address ? (
              <p className="text-[15px] leading-snug">
                <span className="font-semibold">{address.recipient_name}</span>
                <br />
                {[address.line1, address.landmark, villageOf(address.area, locale)]
                  .filter(Boolean)
                  .join(", ")}{" "}
                {address.area.pincode}
              </p>
            ) : (
              <Link
                href="/checkout/address"
                className={textLink("justify-start text-base underline")}
              >
                {t("checkout.page.addAddress")}
              </Link>
            )}
          </div>
          {address && (
            <button
              type="button"
              onClick={() => setIsChoosing(true)}
              className={textLink("min-w-11 self-start")}
            >
              {t("checkout.page.change")}
            </button>
          )}
        </div>
        {deliveryDate && (
          <div className="flex flex-col gap-0.5 border-b border-sand py-3.5">
            <h2 className="text-xs font-semibold tracking-[0.1em] text-muted">
              {t("checkout.page.delivery")}
            </h2>
            <p className="text-[15px]">
              {t("checkout.page.weeklyRun", { day: formatDay(deliveryDate, locale) })}
            </p>
          </div>
        )}
        <PaymentChoice
          options={options}
          hasOnlineItems={cart.online_subtotal_paise > 0}
          hasCodItems={cart.cod_subtotal_paise > 0}
          chosen={choice}
          onChoose={setPayAllOnline}
        />
        <SubstitutionChoice
          lines={cart.lines}
          wishes={wishes}
          usual={quote.substitution_default}
          onChange={setWishes}
        />
        <dl className="flex flex-col gap-2 pt-5 text-sm">
          <div className="flex justify-between">
            <dt className="text-muted">{t("common.count.items", { count: cart.item_count })}</dt>
            <dd>{formatPaise(cart.subtotal_paise)}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-muted">{t("cart.review.fee")}</dt>
            <dd>
              {cart.delivery_fee_paise === 0
                ? t("common.money.free")
                : formatPaise(cart.delivery_fee_paise)}
            </dd>
          </div>
          <div className="flex justify-between text-[17px] font-semibold">
            <dt>{t("cart.review.total")}</dt>
            <dd>{formatPaise(cart.total_paise)}</dd>
          </div>
        </dl>
      </main>
      <div className="flex shrink-0 flex-col gap-2 border-t border-sand px-5 pt-3 pb-4">
        <Notice problem={problem} />
        {choice.cod_payable_paise > 0 && (
          <p className="text-center text-sm text-muted">
            {t("checkout.page.dueSunday", {
              amount: formatPaise(choice.cod_payable_paise),
              weekday,
            })}
          </p>
        )}
        <button
          type="button"
          disabled={isBusy || !address}
          onClick={() => address && placeOrder(address.id, choice.pay_all_online)}
          className={primaryPill()}
        >
          <span className="flex flex-col leading-tight">
            {choice.online_payable_paise > 0
              ? t("checkout.page.pay", { amount: formatPaise(choice.online_payable_paise) })
              : t("checkout.page.place")}
            <span className="text-xs font-semibold text-mango-soft">
              {choice.online_payable_paise > 0
                ? t("checkout.page.secure")
                : t("checkout.page.payOnDelivery", { weekday })}
            </span>
          </span>
          <ArrowCircle />
        </button>
      </div>
      {payment.sheet}
      {isChoosing && (
        <Sheet title={t("checkout.address.choose")} onClose={() => setIsChoosing(false)}>
          <div className="scroll-quiet">
            <AddressBook
              onChosen={() => {
                setIsChoosing(false);
                void onStale();
              }}
            />
          </div>
        </Sheet>
      )}
    </>
  );
}
