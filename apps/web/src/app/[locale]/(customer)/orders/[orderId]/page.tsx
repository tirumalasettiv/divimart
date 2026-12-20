import { MainNav } from "@/components/layout/main-nav";
import { TrackScreen } from "@/components/orders/track-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function OrderPage({ params }: PageProps<"/[locale]/orders/[orderId]">) {
  await pageLocale(params);
  const { orderId } = await params;
  return (
    <>
      <TrackScreen orderId={orderId} />
      <MainNav current="orders" />
    </>
  );
}
