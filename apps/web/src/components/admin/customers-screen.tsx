"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";
import { Flag } from "@/components/admin/card";
import { LastDigitsField } from "@/components/admin/last-digits-field";
import { PagedList } from "@/components/admin/paged-list";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { CustomerRow } from "@/lib/api/types";
import { useQueryFilters } from "@/lib/use-query-filters";

type Filters = { name?: string; mobile_last4?: string };
const MIN_NAME_LENGTH = 2;

export function CustomersScreen() {
  const t = useTranslations("admin.customers");
  const { query, filters, change } = useQueryFilters<keyof Filters>();
  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
      <div className="grid gap-3 pt-4 pb-5 sm:grid-cols-2">
        <TextField
          label={t("name")}
          autoComplete="off"
          maxLength={80}
          defaultValue={filters.get("name") ?? ""}
          onChange={(event) => {
            const name = event.target.value.trim();
            if (name === "" || name.length >= MIN_NAME_LENGTH) change("name", name);
          }}
        />
        <LastDigitsField
          label={t("lastDigits")}
          initial={filters.get("mobile_last4") ?? ""}
          onChange={(digits) => change("mobile_last4", digits)}
        />
      </div>
      <Results key={query} query={query} />
    </>
  );
}

function Results({ query }: { query: string }) {
  const t = useTranslations("admin.customers");
  const load = useCallback(
    (cursor?: string) => {
      const filters: Filters = Object.fromEntries(new URLSearchParams(query));
      return settle(
        api.GET("/api/v1/admin/customers", { params: { query: { ...filters, cursor } } }),
      );
    },
    [query],
  );
  return (
    <PagedList load={load} empty={t("empty")} more={t("more")}>
      {(customer) => <Customer customer={customer} />}
    </PagedList>
  );
}

function Customer({ customer }: { customer: CustomerRow }) {
  const t = useTranslations("admin.customers");
  const locale = useLocale();
  const village = locale === "te" ? customer.village_te : customer.village_en;
  return (
    <Link
      href={`/admin/customers/${customer.id}`}
      className="flex items-center justify-between gap-3 px-4 py-3"
    >
      <span className="flex min-w-0 flex-col">
        <span className="truncate font-bold">{customer.name ?? customer.mobile_masked}</span>
        <span className="text-sm text-muted">
          {customer.mobile_masked} · {village ?? t("noAddress")}
        </span>
      </span>
      {customer.is_cod_defaulter && <Flag>{t("defaulter")}</Flag>}
    </Link>
  );
}
