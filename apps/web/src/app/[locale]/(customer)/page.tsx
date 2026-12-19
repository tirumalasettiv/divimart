import { Welcome } from "@/components/welcome";
import { pageLocale } from "@/i18n/page-locale";

export default async function HomePage({ params }: PageProps<"/[locale]">) {
  await pageLocale(params);
  return <Welcome />;
}
