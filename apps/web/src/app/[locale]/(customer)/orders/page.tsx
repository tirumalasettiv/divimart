import { MainNav } from "@/components/layout/main-nav";
import { OrdersScreen } from "@/components/orders/orders-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function OrdersPage({ params }: PageProps<"/[locale]/orders">) {
  await pageLocale(params);
  return (
    <>
      <OrdersScreen />
      <MainNav current="orders" />
    </>
  );
}
