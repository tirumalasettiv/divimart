"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";
import { Card, Flag } from "@/components/admin/card";
import { PagedList } from "@/components/admin/paged-list";
import { textLink } from "@/components/ui/button-class";
import { CheckField } from "@/components/ui/check-field";
import { LoadError } from "@/components/ui/load-error";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { AdminCategory, AdminProduct } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";
import { useQueryFilters } from "@/lib/use-query-filters";

const MIN_LENGTH = 2;

export function CatalogScreen() {
  const t = useTranslations("admin.catalog");
  const { query, filters, change } = useQueryFilters<"q">();
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-x-5">
        <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
        <span className="flex gap-5">
          <Link href="/admin/catalog/new" className={textLink()}>
            {t("new")}
          </Link>
          <Link href="/admin/catalog/import" className={textLink()}>
            {t("import")}
          </Link>
        </span>
      </div>
      <div className="py-4">
        <TextField
          label={t("search")}
          autoComplete="off"
          maxLength={60}
          defaultValue={filters.get("q") ?? ""}
          onChange={(event) => {
            const q = event.target.value.trim();
            if (q === "" || q.length >= MIN_LENGTH) change("q", q);
          }}
        />
      </div>
      <Products key={query} q={filters.get("q") ?? undefined} />
      <div className="pt-6">
        <CashRules />
      </div>
    </>
  );
}

function Products({ q }: { q?: string }) {
  const t = useTranslations("admin.catalog");
  const load = useCallback(
    (cursor?: string) =>
      settle(api.GET("/api/v1/admin/products", { params: { query: { q, cursor } } })),
    [q],
  );
  return (
    <PagedList load={load} empty={t("empty")} more={t("more")}>
      {(product) => <Row product={product} />}
    </PagedList>
  );
}

function Row({ product }: { product: AdminProduct }) {
  const t = useTranslations("admin.catalog");
  const locale = useLocale();
  return (
    <Link href={`/admin/catalog/${product.id}`} className="block px-4 py-3">
      <span className="flex items-center justify-between gap-3">
        <span className="font-bold">{nameOf(product, locale)}</span>
        {!product.active && <Flag>{t("off")}</Flag>}
      </span>
      {product.variants.map((variant) => (
        <span key={variant.id} className="flex justify-between gap-3 text-sm text-muted">
          <span>
            {packOf(variant, locale)} · {formatPaise(variant.price_paise)}
          </span>
          <span className="tabular-nums">
            {t("stock", {
              free: variant.stock_qty - variant.reserved_qty,
              stock: variant.stock_qty,
            })}
          </span>
        </span>
      ))}
    </Link>
  );
}

const loadCategories = () => settle(api.GET("/api/v1/admin/categories"));

function CashRules() {
  const t = useTranslations("admin.catalog");
  const { result, reload } = useLoaded(loadCategories);
  const { run, problem, isBusy } = useAction();
  const locale = useLocale();
  if (!result) return null;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;

  const change = (category: AdminCategory) =>
    run(
      () =>
        settle(
          api.PATCH("/api/v1/admin/categories/{category_id}", {
            params: { path: { category_id: category.id } },
            body: { cod_eligible: !category.cod_eligible },
          }),
        ),
      () => void reload(),
    );

  return (
    <Card title={t("cash")}>
      <p className="text-sm text-muted">{t("cashHint")}</p>
      {result.data.map((category) => (
        <CheckField
          key={category.id}
          label={nameOf(category, locale)}
          checked={category.cod_eligible}
          disabled={isBusy}
          onChange={() => change(category)}
        />
      ))}
      <Notice problem={problem} />
    </Card>
  );
}
