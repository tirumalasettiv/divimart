import { OrdersBook } from "@/components/admin/orders-book";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminOrdersPage({ params }: PageProps<"/[locale]/admin/orders">) {
  await pageLocale(params);
  return <OrdersBook />;
}
