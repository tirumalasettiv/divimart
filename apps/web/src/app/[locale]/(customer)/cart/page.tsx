import { CartScreen } from "@/components/cart/cart-screen";
import { pageLocale } from "@/i18n/page-locale";
import { getCurrentSlot } from "@/lib/api/server";
import { formatDay } from "@/lib/format";

export default async function CartPage({ params }: PageProps<"/[locale]/cart">) {
  const locale = await pageLocale(params);
  const slot = await getCurrentSlot();
  return <CartScreen deliveryDay={slot.ok ? formatDay(slot.data.delivery_date, locale) : null} />;
}
