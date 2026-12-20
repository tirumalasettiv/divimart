"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";
import { LastDigitsField } from "@/components/admin/last-digits-field";
import { OrderRow } from "@/components/admin/order-row";
import { PagedList } from "@/components/admin/paged-list";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { SelectField } from "@/components/ui/select-field";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { OrderFilters, OrderRow as Row } from "@/lib/api/types";
import { formatDay } from "@/lib/format";
import { villageOf } from "@/lib/local-text";
import { useLoaded } from "@/lib/use-loaded";
import { useQueryFilters } from "@/lib/use-query-filters";

const PAYMENT_STATES = ["unpaid", "cod_due", "paid"] as const;

type Filters = {
  slot_id?: string;
  area_id?: string;
  payment_state?: Row["payment_state"];
  mobile_last4?: string;
};

const loadChoices = () => settle(api.GET("/api/v1/admin/orders/filters"));

export function OrdersBook() {
  const t = useTranslations("admin.orders");
  const { query, filters, change } = useQueryFilters<keyof Filters>();
  const { result, reload } = useLoaded(loadChoices);
  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
      {result === null && <Loading rows={1} />}
      {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
      {result?.ok && <FilterBar choices={result.data} filters={filters} onChange={change} />}
      <Results key={query} query={query} />
    </>
  );
}

function Results({ query }: { query: string }) {
  const t = useTranslations("admin.orders");
  const load = useCallback(
    (cursor?: string) => {
      const filters: Filters = Object.fromEntries(new URLSearchParams(query));
      return settle(api.GET("/api/v1/admin/orders", { params: { query: { ...filters, cursor } } }));
    },
    [query],
  );
  return (
    <div className="pt-5">
      <PagedList load={load} empty={t("empty")} more={t("more")}>
        {(order) => <OrderRow order={order} />}
      </PagedList>
    </div>
  );
}

function FilterBar({
  choices,
  filters,
  onChange,
}: {
  choices: OrderFilters;
  filters: URLSearchParams;
  onChange: (name: keyof Filters, value: string) => void;
}) {
  const t = useTranslations("admin.orders");
  const locale = useLocale();
  return (
    <div className="grid grid-cols-1 gap-3 pt-4 sm:grid-cols-2 lg:grid-cols-4">
      <SelectField
        label={t("delivery")}
        value={filters.get("slot_id") ?? ""}
        onChange={(event) => onChange("slot_id", event.target.value)}
      >
        <option value="">{t("allDeliveries")}</option>
        {choices.slots.map((slot) => (
          <option key={slot.id} value={slot.id}>
            {formatDay(slot.delivery_date, locale)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("village")}
        value={filters.get("area_id") ?? ""}
        onChange={(event) => onChange("area_id", event.target.value)}
      >
        <option value="">{t("allVillages")}</option>
        {choices.areas.map((area) => (
          <option key={area.id} value={area.id}>
            {villageOf(area, locale)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("payment")}
        value={filters.get("payment_state") ?? ""}
        onChange={(event) => onChange("payment_state", event.target.value)}
      >
        <option value="">{t("allPayments")}</option>
        {PAYMENT_STATES.map((state) => (
          <option key={state} value={state}>
            {t(`state.${state}`)}
          </option>
        ))}
      </SelectField>
      <LastDigitsField
        label={t("lastDigits")}
        initial={filters.get("mobile_last4") ?? ""}
        onChange={(digits) => onChange("mobile_last4", digits)}
      />
    </div>
  );
}
