import { ImportScreen } from "@/components/admin/import-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminImportPage({
  params,
}: PageProps<"/[locale]/admin/catalog/import">) {
  await pageLocale(params);
  return <ImportScreen />;
}
