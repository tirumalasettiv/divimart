import "@fontsource-variable/inter";
import "@fontsource-variable/noto-sans-telugu";
import "@/app/globals.css";
import { SerwistProvider } from "@serwist/turbopack/react";
import type { Metadata, Viewport } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import { pageLocale } from "@/i18n/page-locale";
import { routing } from "@/i18n/routing";

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: LayoutProps<"/[locale]">): Promise<Metadata> {
  const locale = await pageLocale(params);
  const t = await getTranslations({ locale, namespace: "app" });
  return {
    title: t("name"),
    description: t("description"),
    manifest: "/manifest.webmanifest",
    icons: { icon: "/icons/icon-192.png", apple: "/icons/icon-192.png" },
    formatDetection: { telephone: false },
  };
}

export const viewport: Viewport = { themeColor: "#1e1410" };

export default async function LocaleLayout({ children, params }: LayoutProps<"/[locale]">) {
  const locale = await pageLocale(params);

  return (
    <html lang={locale}>
      <body>
        <SerwistProvider
          swUrl="/serwist/sw.js"
          cacheOnNavigation={false}
          disable={process.env.NODE_ENV === "development"}
        >
          <NextIntlClientProvider>{children}</NextIntlClientProvider>
        </SerwistProvider>
      </body>
    </html>
  );
}
