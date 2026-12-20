"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useState } from "react";
import { Card, Flag, Line } from "@/components/admin/card";
import { OrderRow } from "@/components/admin/order-row";
import { PagedList } from "@/components/admin/paged-list";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { CustomerDetail as Detail } from "@/lib/api/types";
import { formatDay, formatDayTime, formatMobile } from "@/lib/format";
import { villageOf } from "@/lib/local-text";
import { useLoaded } from "@/lib/use-loaded";

export function CustomerDetail({ customerId }: { customerId: string }) {
  const t = useTranslations("admin.customer");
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
      <Link href="/admin/customers" className={textLink()}>
        {t("back")}
      </Link>
      {result === null && <Loading />}
      {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
      {result?.ok && <Loaded customer={result.data} onChanged={reload} />}
    </>
  );
}

function Loaded({ customer, onChanged }: { customer: Detail; onChanged: () => void }) {
  const t = useTranslations("admin.customer");
  const tOrders = useTranslations("admin.orders");
  const locale = useLocale();
  const name = customer.addresses.find((address) => address.is_default)?.recipient_name;
  const loadOrders = useCallback(
    (cursor?: string) =>
      settle(
        api.GET("/api/v1/admin/orders", {
          params: { query: { customer_id: customer.id, cursor } },
        }),
      ),
    [customer.id],
  );
  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">{name ?? customer.mobile_masked}</h1>
      <p className="text-sm text-muted">
        {t("joined", { day: formatDay(customer.joined_at, locale) })}
      </p>
      <Mobile customer={customer} />
      <Link href={`/admin/customers/${customer.id}/order`} className={textLink()}>
        {t("phoneOrder")}
      </Link>
      <div className="grid gap-4 pt-3 lg:grid-cols-2">
        <CashOnDelivery customer={customer} onChanged={onChanged} />
        <Card title={t("addresses")}>
          {customer.addresses.length === 0 && <p className="text-muted">{t("noAddresses")}</p>}
          <ul className="divide-y divide-sand">
            {customer.addresses.map((address) => (
              <li key={address.id} className="py-2">
                <p className="font-semibold">{address.recipient_name}</p>
                <p>
                  {[address.line1, address.landmark, villageOf(address.area, locale)]
                    .filter(Boolean)
                    .join(", ")}{" "}
                  {address.area.pincode}
                </p>
                <p className="text-sm text-muted">{address.recipient_mobile_masked}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>
      <h2 className="pt-6 pb-2 text-lg font-bold tracking-tight">{t("orders")}</h2>
      <PagedList load={loadOrders} empty={tOrders("empty")} more={tOrders("more")}>
        {(order) => <OrderRow order={order} />}
      </PagedList>
    </>
  );
}

function Mobile({ customer }: { customer: Detail }) {
  const t = useTranslations("admin");
  const [mobile, setMobile] = useState<string>();
  const [problem, setProblem] = useState<Problem | null>(null);

  async function reveal() {
    const revealed = await settle(
      api.POST("/api/v1/admin/customers/{customer_id}/reveal-mobile", {
        params: { path: { customer_id: customer.id } },
      }),
    );
    setProblem(revealed.ok ? null : revealed.problem);
    if (revealed.ok) setMobile(revealed.data.mobile);
  }

  return (
    <div className="flex flex-wrap items-center gap-x-3">
      {mobile ? (
        <a href={`tel:${mobile}`} className={textLink()}>
          {formatMobile(mobile)}
        </a>
      ) : (
        <>
          <span className="tabular-nums">{customer.mobile_masked}</span>
          <button type="button" onClick={reveal} className={textLink()}>
            {t("customer.reveal")}
          </button>
          <span className="text-sm text-muted">{t("order.revealHint")}</span>
        </>
      )}
      <Notice problem={problem} />
    </div>
  );
}

function CashOnDelivery({ customer, onChanged }: { customer: Detail; onChanged: () => void }) {
  const t = useTranslations("admin.customer");
  const tRow = useTranslations("admin.customers");
  const locale = useLocale();
  const [reason, setReason] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const isFlagged = customer.is_cod_defaulter;

  async function change(event: FormEvent) {
    event.preventDefault();
    setIsBusy(true);
    const changed = await settle(
      api.PATCH("/api/v1/admin/customers/{customer_id}", {
        params: { path: { customer_id: customer.id } },
        body: { is_cod_defaulter: !isFlagged, reason },
      }),
    );
    setIsBusy(false);
    setProblem(changed.ok ? null : changed.problem);
    if (!changed.ok) return;
    setReason("");
    onChanged();
  }

  return (
    <Card title={t("cash")}>
      {isFlagged && <Flag>{tRow("defaulter")}</Flag>}
      <p>{t(isFlagged ? "refused" : "allowed")}</p>
      <p className="py-2 font-semibold">{t("failures", { count: customer.cod_failures.length })}</p>
      {customer.cod_failures.length > 0 && (
        <ul className="mb-3 divide-y divide-sand rounded-2xl border border-sand">
          {customer.cod_failures.map((order) => (
            <li key={order.id}>
              <OrderRow order={order} />
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={change} className="flex flex-col gap-3">
        <TextField
          label={t("reason")}
          required
          maxLength={500}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
        <Notice problem={problem} />
        <button type="submit" disabled={isBusy || !reason.trim()} className={outlinePill()}>
          {t(isFlagged ? "clear" : "flag")}
        </button>
      </form>
      {customer.flag_events.length > 0 && (
        <dl className="pt-3">
          {customer.flag_events.map((event) => (
            <Line
              key={event.changed_at}
              label={`${t(event.is_flagged ? "flagged" : "cleared")}: ${event.reason}`}
            >
              {formatDayTime(event.changed_at, locale)}
            </Line>
          ))}
        </dl>
      )}
    </Card>
  );
}
