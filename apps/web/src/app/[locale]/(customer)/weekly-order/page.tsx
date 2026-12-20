import { WeeklyOrderScreen } from "@/components/orders/weekly-order-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function WeeklyOrderPage({ params }: PageProps<"/[locale]/weekly-order">) {
  await pageLocale(params);
  return <WeeklyOrderScreen />;
}
