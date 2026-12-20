import { SettingsScreen } from "@/components/admin/settings-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminSettingsPage({ params }: PageProps<"/[locale]/admin/settings">) {
  await pageLocale(params);
  return <SettingsScreen />;
}
