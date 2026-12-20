import { ConfirmedScreen } from "@/components/orders/confirmed-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function ConfirmedPage({
  params,
}: PageProps<"/[locale]/orders/[orderId]/confirmed">) {
  await pageLocale(params);
  const { orderId } = await params;
  return <ConfirmedScreen orderId={orderId} />;
}
