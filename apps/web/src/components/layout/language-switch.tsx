"use client";

import { type Locale, useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { usePathname, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import { cn } from "@/lib/cn";

const CHOICES = [
  { locale: "en", text: "EN", name: "english" },
  { locale: "te", text: "తె", name: "telugu" },
] as const;

export function LanguageSwitch({ savesToProfile }: { savesToProfile: boolean }) {
  const t = useTranslations("common.language");
  const current = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();

  function choose(locale: Locale) {
    if (locale === current) return;
    // Saved to the customer's profile too, so text messages arrive in the same language.
    if (savesToProfile) void settle(api.PATCH("/api/v1/me", { body: { language: locale } }));
    router.replace(search.size ? `${pathname}?${search}` : pathname, { locale });
  }

  return (
    <div
      role="group"
      aria-label={t("label")}
      className="flex shrink-0 gap-0.5 rounded-full bg-paper/12 p-[3px]"
    >
      {CHOICES.map(({ locale, text, name }) => (
        <button
          key={locale}
          type="button"
          lang={locale}
          aria-label={t(name)}
          aria-pressed={locale === current}
          onClick={() => choose(locale)}
          className={cn(
            "h-11 min-w-11 rounded-full text-[15px] font-semibold text-parchment",
            locale === current && "bg-mango font-bold text-ink",
          )}
        >
          {text}
        </button>
      ))}
    </div>
  );
}
