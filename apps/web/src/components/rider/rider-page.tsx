import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { Brand } from "@/components/layout/brand";
import { LanguageSwitch } from "@/components/layout/language-switch";
import { RoundScreen } from "@/components/rider/round-screen";
import { Leaf } from "@/components/ui/icons";

/** Holds nobody's data, so the phone may keep it and open it without signal. */
export async function RiderPage() {
  const t = await getTranslations("rider.header");
  return (
    <div className="mx-auto min-h-dvh max-w-[430px] bg-paper">
      <header className="flex items-center gap-2 bg-ink px-4 py-3">
        <Leaf />
        <Brand />
        <span className="text-sm font-semibold text-parchment">{t("title")}</span>
        <span className="ml-auto">
          <Suspense>
            <LanguageSwitch savesToProfile={false} />
          </Suspense>
        </span>
      </header>
      <main className="px-4 py-4">
        <RoundScreen />
      </main>
    </div>
  );
}
