import { CustomersScreen } from "@/components/admin/customers-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminCustomersPage({
  params,
}: PageProps<"/[locale]/admin/customers">) {
  await pageLocale(params);
  return <CustomersScreen />;
}
