"use client";

import { useLocale, useTranslations } from "next-intl";
import { ProductPicture } from "@/components/product-picture";
import { AddControl } from "@/components/shop/add-control";
import { Link } from "@/i18n/navigation";
import type { Product, Variant } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";

export function ProductRow({ product, variant }: { product: Product; variant: Variant }) {
  const t = useTranslations("shop.list");
  const locale = useLocale();
  const href = `/products/${product.slug}`;

  return (
    <li className="flex items-center gap-3.5 border-b border-sand py-3.5">
      <Link
        href={href}
        // The name beside it is the same link, so one of the two is enough for a screen reader.
        aria-hidden="true"
        tabIndex={-1}
        className="size-[76px] shrink-0 rounded-[14px] bg-cream p-2"
      >
        <ProductPicture product={product} sizes="76px" />
      </Link>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <Link href={href} className="text-[19px] leading-snug font-bold">
          {nameOf(product, locale)}
        </Link>
        <span className="text-sm text-muted">{packOf(variant, locale)}</span>
        <div className="mt-1 flex items-center justify-between gap-2">
          <span className="flex flex-wrap items-center gap-x-2">
            <span className="text-[19px] font-bold">{formatPaise(variant.price_paise)}</span>
            {product.cod_eligible && (
              <span className="rounded-md bg-mango-soft px-2 py-px text-xs font-bold whitespace-nowrap">
                {t("cashOk")}
              </span>
            )}
          </span>
          <AddControl product={product} variant={variant} />
        </div>
      </div>
    </li>
  );
}
