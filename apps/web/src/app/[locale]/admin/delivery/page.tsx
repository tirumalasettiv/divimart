import { DeliveryScreen } from "@/components/admin/delivery-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminDeliveryPage({ params }: PageProps<"/[locale]/admin/delivery">) {
  await pageLocale(params);
  return <DeliveryScreen />;
}
