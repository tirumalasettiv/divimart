import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";
import { PageTitle } from "@/components/layout/page-title";
import { PhoneFrame } from "@/components/layout/phone-frame";
import { PolicyLinks } from "@/components/layout/policy-links";
import { pageLocale } from "@/i18n/page-locale";
import { isPolicy, POLICIES, POLICY_NAMES } from "@/lib/policies";

export const generateStaticParams = () => POLICY_NAMES.map((policy) => ({ policy }));

export default async function PolicyPage({ params }: PageProps<"/[locale]/policies/[policy]">) {
  await pageLocale(params);
  const { policy } = await params;
  if (!isPolicy(policy)) notFound();
  const t = await getTranslations("policies");
  const sections = Array.from({ length: POLICIES[policy] }, (_, index) => `s${index + 1}`);
  return (
    <PhoneFrame>
      <PageTitle title={t(`${policy}.title`)} backTo="/" />
      <main className="flex-1 scroll-quiet px-5 pt-4 pb-8">
        <p className="rounded-2xl bg-mango-soft px-4 py-3 text-sm font-semibold">
          {t("page.draft")}
        </p>
        {sections.map((section) => (
          <section key={section} className="pt-5">
            {/* The names are built, so their type is checked by the test that reads every page. */}
            <h2 className="text-lg font-bold">{t(`${policy}.${section}.heading` as never)}</h2>
            <p className="pt-1 leading-relaxed">{t(`${policy}.${section}.text` as never)}</p>
          </section>
        ))}
        <div className="pt-8">
          <PolicyLinks />
        </div>
      </main>
    </PhoneFrame>
  );
}
