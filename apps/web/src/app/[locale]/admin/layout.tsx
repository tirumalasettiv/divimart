import { getTranslations } from "next-intl/server";
import { AdminNav } from "@/components/admin/admin-nav";
import { Brand } from "@/components/layout/brand";
import { LanguageSwitch } from "@/components/layout/language-switch";
import { LogOut } from "@/components/layout/log-out";
import { Leaf } from "@/components/ui/icons";
import { pageLocale } from "@/i18n/page-locale";

// A static page would need <Suspense> around the language switch, which then appears late.
export const dynamic = "force-dynamic";

/** `proxy.ts` sends everyone but admins away from here, and the API refuses them. */
export default async function AdminLayout({ children, params }: LayoutProps<"/[locale]/admin">) {
  await pageLocale(params);
  const t = await getTranslations("admin.header");
  return (
    <div className="flex min-h-dvh flex-col bg-paper print:bg-white">
      <header className="bg-ink print:hidden">
        <div className="mx-auto flex max-w-5xl items-center gap-2 px-4 py-3">
          <Leaf />
          <Brand />
          <span className="text-sm font-semibold text-parchment">{t("title")}</span>
          <span className="ml-auto">
            <LanguageSwitch savesToProfile={false} />
          </span>
        </div>
        <AdminNav />
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6">{children}</main>
      <footer className="mx-auto w-full max-w-5xl px-4 pb-6 print:hidden">
        <LogOut />
      </footer>
    </div>
  );
}
