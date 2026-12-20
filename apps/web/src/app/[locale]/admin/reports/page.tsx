import { ReportsScreen } from "@/components/admin/reports-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminReportsPage({ params }: PageProps<"/[locale]/admin/reports">) {
  await pageLocale(params);
  return <ReportsScreen />;
}
