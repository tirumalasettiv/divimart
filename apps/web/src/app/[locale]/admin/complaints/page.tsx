import { ComplaintsScreen } from "@/components/admin/complaints-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminComplaintsPage({
  params,
}: PageProps<"/[locale]/admin/complaints">) {
  await pageLocale(params);
  return <ComplaintsScreen />;
}
