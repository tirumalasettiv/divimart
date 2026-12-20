import { PhoneOrderScreen } from "@/components/admin/phone-order-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminPhoneOrderPage({
  params,
}: PageProps<"/[locale]/admin/customers/[customerId]/order">) {
  await pageLocale(params);
  const { customerId } = await params;
  return <PhoneOrderScreen customerId={customerId} />;
}
