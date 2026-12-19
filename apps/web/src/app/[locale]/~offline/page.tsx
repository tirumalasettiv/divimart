import { getTranslations } from "next-intl/server";
import { pageLocale } from "@/i18n/page-locale";

export default async function OfflinePage({ params }: PageProps<"/[locale]/~offline">) {
  await pageLocale(params);
  const t = await getTranslations("offline.page");
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-3 px-5">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <p className="text-muted">{t("hint")}</p>
    </main>
  );
}
