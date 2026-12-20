import { CatalogScreen } from "@/components/admin/catalog-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminCatalogPage({ params }: PageProps<"/[locale]/admin/catalog">) {
  await pageLocale(params);
  return <CatalogScreen />;
}
