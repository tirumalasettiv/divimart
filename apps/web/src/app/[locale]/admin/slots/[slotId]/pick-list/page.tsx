import { PickListSheet } from "@/components/admin/pick-list-sheet";
import { pageLocale } from "@/i18n/page-locale";

export default async function PickListPage({
  params,
}: PageProps<"/[locale]/admin/slots/[slotId]/pick-list">) {
  await pageLocale(params);
  const { slotId } = await params;
  return <PickListSheet slotId={slotId} />;
}
