import { useLocale } from "next-intl";
import { Suspense } from "react";
import { Brand } from "@/components/layout/brand";
import { LanguageSwitch } from "@/components/layout/language-switch";
import { SlotPill } from "@/components/layout/slot-pill";
import { Leaf } from "@/components/ui/icons";
import type { Slot } from "@/lib/api/types";

/** On a narrow phone the name gives way to the delivery day. Telugu needs more room for that day. */
const HIDE_NAME = { en: "max-[359px]:sr-only", te: "max-[389px]:sr-only" };

export function AppHeader({
  slot,
  isSignedIn,
  hasTelugu,
}: {
  slot?: Slot;
  isSignedIn: boolean;
  hasTelugu: boolean;
}) {
  const locale = useLocale();
  return (
    <header className="flex shrink-0 items-center justify-between gap-2 rounded-b-[28px] bg-ink px-4 py-3">
      <span className="flex shrink-0 items-center gap-2">
        <Leaf />
        <span className={slot && HIDE_NAME[locale]}>
          <Brand />
        </span>
      </span>
      {slot && <SlotPill slot={slot} />}
      {hasTelugu && (
        <Suspense>
          <LanguageSwitch savesToProfile={isSignedIn} />
        </Suspense>
      )}
    </header>
  );
}
