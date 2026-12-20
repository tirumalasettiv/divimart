import { NewProductScreen } from "@/components/admin/product-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminNewProductPage({
  params,
}: PageProps<"/[locale]/admin/catalog/new">) {
  await pageLocale(params);
  return <NewProductScreen />;
}
