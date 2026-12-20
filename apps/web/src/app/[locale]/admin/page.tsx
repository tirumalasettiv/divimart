import { SlotDashboard } from "@/components/admin/slot-dashboard";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminPage({ params }: PageProps<"/[locale]/admin">) {
  await pageLocale(params);
  return <SlotDashboard />;
}
