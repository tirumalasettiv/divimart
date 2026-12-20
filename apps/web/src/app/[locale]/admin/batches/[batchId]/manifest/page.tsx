import { ManifestSheet } from "@/components/admin/manifest-sheet";
import { pageLocale } from "@/i18n/page-locale";

export default async function ManifestPage({
  params,
}: PageProps<"/[locale]/admin/batches/[batchId]/manifest">) {
  await pageLocale(params);
  const { batchId } = await params;
  return <ManifestSheet batchId={batchId} />;
}
