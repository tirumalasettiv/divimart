"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useCart } from "@/components/cart/cart-provider";
import { CartSheet } from "@/components/cart/cart-sheet";
import { ProductRow } from "@/components/shop/product-row";
import { useSearch } from "@/components/shop/use-search";
import { ArrowRight } from "@/components/ui/icons";
import { Notice } from "@/components/ui/notice";
import type { Category, Product } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatPaise } from "@/lib/format";
import { nameOf } from "@/lib/local-text";

export function ShopScreen({
  categories,
  products,
  deliveryDay,
}: {
  categories: Category[];
  products: Product[];
  deliveryDay: string;
}) {
  const t = useTranslations();
  const locale = useLocale();
  const { cart, itemCount, problem } = useCart();
  const [category, setCategory] = useState<string | null>(null);
  const search = useSearch();
  const [isSheetOpen, setIsSheetOpen] = useState(false);

  const tabs = [
    { slug: null, label: t("shop.list.all") },
    ...categories.map((item) => ({ slug: item.slug, label: nameOf(item, locale) })),
  ];
  const shown = search.isSearching
    ? search.result?.ok
      ? search.result.data
      : []
    : products.filter((product) => !category || product.category_slug === category);
  const hasItems = cart !== null && itemCount > 0;

  return (
    <>
      <main className="flex min-h-0 flex-1 flex-col">
        <h1 className="sr-only">{t("shop.list.title")}</h1>
        <div className="shrink-0 px-5 pt-3">
          <input
            type="search"
            aria-label={t("shop.list.search")}
            placeholder={t("shop.list.search")}
            maxLength={60}
            value={search.typed}
            onChange={(event) => search.setTyped(event.target.value)}
            className="h-11 w-full rounded-full border-[1.5px] border-sand-deep bg-white px-4 text-base"
          />
        </div>
        <div className={cn("shrink-0 px-5 pt-0.5", search.isSearching && "hidden")}>
          <div
            role="group"
            aria-label={t("shop.list.categories")}
            className="flex [scrollbar-width:none] gap-[22px] overflow-x-auto border-b border-sand"
          >
            {tabs.map(({ slug, label }) => (
              <button
                key={label}
                type="button"
                aria-pressed={slug === category}
                onClick={() => setCategory(slug)}
                className={cn(
                  "-mb-px h-13 border-b-[3px] border-transparent text-lg font-medium whitespace-nowrap text-muted",
                  slug === category && "border-brand font-bold text-brand",
                )}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="flex-1 scroll-quiet px-5 pb-43">
          <div className="sticky top-0 pt-2 empty:hidden">
            <Notice
              problem={
                problem ?? (search.result && !search.result.ok ? search.result.problem : null)
              }
            />
          </div>
          <ul>
            {shown.flatMap((product) =>
              product.variants.map((variant) => (
                <ProductRow key={variant.id} product={product} variant={variant} />
              )),
            )}
          </ul>
          {search.result?.ok && shown.length === 0 && (
            <p role="status" className="py-8 text-lg font-semibold">
              {t("shop.list.noMatch", { q: search.q })}
            </p>
          )}
          {!search.isSearching && shown.length === 0 && (
            <p role="status" className="py-8 text-lg font-semibold">
              {t("shop.list.allSoldOut")}
            </p>
          )}
          <p className="mt-3.5 text-xs text-faint">{t("shop.list.cashNote")}</p>
        </div>
      </main>
      {hasItems && (
        <button
          type="button"
          onClick={() => setIsSheetOpen(true)}
          className="absolute inset-x-4 bottom-[90px] flex h-14 items-center justify-between rounded-full bg-brand pr-1.5 pl-[22px] text-left text-white shadow-button"
        >
          <span className="flex flex-col leading-tight">
            <span className="text-xs font-semibold text-mango-soft">
              {t("common.count.items", { count: itemCount })}
            </span>
            <span className="text-[17px] font-bold">{formatPaise(cart.subtotal_paise)}</span>
          </span>
          <span className="flex h-11 items-center gap-1.5 rounded-full bg-mango px-4 text-[15px] font-bold text-ink">
            {t("shop.bar.review")}
            <ArrowRight />
          </span>
        </button>
      )}
      {hasItems && isSheetOpen && (
        <CartSheet cart={cart} deliveryDay={deliveryDay} onClose={() => setIsSheetOpen(false)} />
      )}
    </>
  );
}
