import { MainNav } from "@/components/layout/main-nav";
import { ShopScreen } from "@/components/shop/shop-screen";
import { LoadError } from "@/components/ui/load-error";
import { pageLocale } from "@/i18n/page-locale";
import { getCategories, getCurrentSlot, getProducts } from "@/lib/api/server";
import { formatDay } from "@/lib/format";

export default async function ShopPage({ params }: PageProps<"/[locale]">) {
  const locale = await pageLocale(params);
  const [categories, products, slot] = await Promise.all([
    getCategories(),
    getProducts(),
    getCurrentSlot(),
  ]);
  return (
    <>
      {categories.ok && products.ok ? (
        <ShopScreen
          categories={categories.data}
          products={products.data.items}
          deliveryDay={slot.ok ? formatDay(slot.data.delivery_date, locale) : ""}
        />
      ) : (
        <main className="flex-1 px-5">
          <LoadError />
        </main>
      )}
      <MainNav current="shop" />
    </>
  );
}
