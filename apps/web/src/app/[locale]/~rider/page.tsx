import { RiderPage } from "@/components/rider/rider-page";
import { pageLocale } from "@/i18n/page-locale";

export default async function RiderShellPage({ params }: PageProps<"/[locale]/~rider">) {
  await pageLocale(params);
  return <RiderPage />;
}
