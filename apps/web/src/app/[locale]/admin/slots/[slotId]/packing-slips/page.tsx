import { PackingSlipsSheet } from "@/components/admin/packing-slips-sheet";
import { pageLocale } from "@/i18n/page-locale";

export default async function PackingSlipsPage({
  params,
}: PageProps<"/[locale]/admin/slots/[slotId]/packing-slips">) {
  await pageLocale(params);
  const { slotId } = await params;
  return <PackingSlipsSheet slotId={slotId} />;
}
