import { OrderDetail } from "@/components/admin/order-detail";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminOrderPage({
  params,
}: PageProps<"/[locale]/admin/orders/[orderId]">) {
  await pageLocale(params);
  const { orderId } = await params;
  return <OrderDetail orderId={orderId} />;
}
