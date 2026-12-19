import { useTranslations } from "next-intl";

export function Welcome() {
  const t = useTranslations();
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-3 px-5">
      <h1 className="text-4xl font-bold text-brand">{t("app.name")}</h1>
      <p className="text-lg">{t("home.welcome.tagline")}</p>
      <p className="text-muted">{t("home.welcome.schedule")}</p>
    </main>
  );
}
