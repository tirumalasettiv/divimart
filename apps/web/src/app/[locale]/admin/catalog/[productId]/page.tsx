import { ProductScreen } from "@/components/admin/product-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AdminProductPage({
  params,
}: PageProps<"/[locale]/admin/catalog/[productId]">) {
  await pageLocale(params);
  const { productId } = await params;
  return <ProductScreen productId={productId} />;
}
