import { CheckoutScreen } from "@/components/checkout/checkout-screen";
import { pageLocale } from "@/i18n/page-locale";
import { getCurrentSlot } from "@/lib/api/server";

export default async function CheckoutPage({ params }: PageProps<"/[locale]/checkout">) {
  await pageLocale(params);
  const slot = await getCurrentSlot();
  return <CheckoutScreen deliveryDate={slot.ok ? slot.data.delivery_date : null} />;
}
