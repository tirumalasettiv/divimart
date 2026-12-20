import { getLocale, getTranslations } from "next-intl/server";
import { MainNav } from "@/components/layout/main-nav";
import { PageTitle } from "@/components/layout/page-title";
import { ProductPicture } from "@/components/product-picture";
import { AddControl } from "@/components/shop/add-control";
import { LoadError } from "@/components/ui/load-error";
import { pageLocale } from "@/i18n/page-locale";
import { getProduct } from "@/lib/api/server";
import type { Product } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";

const PER = { kg: "perKg", l: "perL", piece: "perPiece" } as const;

export default async function ProductPage({ params }: PageProps<"/[locale]/products/[slug]">) {
  const locale = await pageLocale(params);
  const { slug } = await params;
  const product = await getProduct(slug);
  return (
    <>
      {product.ok ? (
        <>
          <PageTitle title={nameOf(product.data, locale)} backTo="/" />
          <Packs product={product.data} />
        </>
      ) : (
        <main className="flex-1 px-5">
          <LoadError message={product.problem.title} />
        </main>
      )}
      <MainNav current="shop" />
    </>
  );
}

async function Packs({ product }: { product: Product }) {
  const t = await getTranslations("shop.product");
  const locale = await getLocale();
  return (
    <main className="flex-1 scroll-quiet px-5 pt-5 pb-27">
      <div className="mx-auto aspect-square w-full max-w-72 rounded-[28px] bg-cream p-8">
        <ProductPicture product={product} sizes="288px" />
      </div>
      <p className="mt-5 inline-block rounded-md bg-mango-soft px-3 py-1 text-sm font-bold">
        {t(product.cod_eligible ? "cod" : "online")}
      </p>
      <h2 className="sr-only">{t("packs")}</h2>
      <ul>
        {product.variants.map((variant) => (
          <li
            key={variant.id}
            className="flex items-center justify-between gap-3 border-b border-sand py-4"
          >
            <span className="min-w-0">
              <span className="block text-[17px] font-semibold">{packOf(variant, locale)}</span>
              <span className="text-[19px] font-bold">{formatPaise(variant.price_paise)}</span>{" "}
              {variant.mrp_paise > variant.price_paise && (
                <s className="text-sm text-muted">{formatPaise(variant.mrp_paise)}</s>
              )}
              <span className="block text-sm text-muted">
                {t(PER[variant.measure], { price: formatPaise(variant.price_per_measure_paise) })}
              </span>
            </span>
            <AddControl product={product} variant={variant} />
          </li>
        ))}
      </ul>
    </main>
  );
}
