import { CustomerDetail } from "@/components/admin/customer-detail";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminCustomerPage({
  params,
}: PageProps<"/[locale]/admin/customers/[customerId]">) {
  await pageLocale(params);
  const { customerId } = await params;
  return <CustomerDetail customerId={customerId} />;
}
