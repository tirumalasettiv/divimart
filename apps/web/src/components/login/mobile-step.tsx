"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { PolicyLinks } from "@/components/layout/policy-links";
import { parseMobile, sendCode } from "@/components/login/send-code";
import { ProductArt } from "@/components/product-art";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { primaryPill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import type { Problem } from "@/lib/api/result";
import type { OtpPurpose } from "@/lib/api/types";
import type { PendingCode } from "@/lib/pending-code";
import { useIsReady } from "@/lib/use-is-ready";

const ON_SHOW = [
  ["sona-masoori-rice", "rice"],
  ["toor-dal", "pulses"],
  ["tomato", "vegetables"],
  ["brinjal", "vegetables"],
] as const;

export function MobileStep({
  purpose,
  onSent,
  onUsePassword,
}: {
  purpose: OtpPurpose;
  onSent: (code: PendingCode) => void;
  onUsePassword: () => void;
}) {
  const t = useTranslations("login");
  const locale = useLocale();
  const isReady = useIsReady();
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isSending, setIsSending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Read from the field itself, which keeps what was typed before the page was ready.
    const mobile = parseMobile(String(new FormData(event.currentTarget).get("mobile")));
    if (!mobile) {
      setProblem({ code: "invalid_mobile", title: t("mobile.invalid"), status: 0 });
      return;
    }
    setIsSending(true);
    const sent = await sendCode(mobile, purpose, locale);
    setIsSending(false);
    if (sent.ok) onSent(sent.data);
    else setProblem(sent.problem);
  }

  return (
    <main className="flex flex-1 scroll-quiet flex-col px-6 pt-5 pb-6">
      {purpose === "signup" ? (
        <>
          <div className="mt-3 flex flex-col gap-3.5">
            <p className="text-xs font-semibold tracking-[0.13em] text-muted">
              {t("mobile.eyebrow")}
            </p>
            <h1 className="text-[38px] leading-[1.08] font-semibold tracking-tight">
              {t("mobile.title")}
            </h1>
          </div>
          <div className="mt-7 flex gap-2.5">
            {ON_SHOW.map(([product, category]) => (
              <div key={product} className="size-16 rounded-xl bg-cream p-2">
                <ProductArt product={product} category={category} />
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="mt-3 flex flex-col gap-2.5">
          <h1 className="text-3xl font-semibold tracking-tight">{t("reset.title")}</h1>
          <p className="text-[15px] text-muted">{t("reset.hint")}</p>
        </div>
      )}
      <form onSubmit={submit} noValidate className="mt-auto flex flex-col gap-3.5 pt-8">
        <TextField
          label={t("mobile.field")}
          prefix="+91"
          type="tel"
          inputMode="numeric"
          autoComplete="tel-national"
          name="mobile"
          onChange={() => setProblem(null)}
        />
        <Notice problem={problem} />
        <button type="submit" disabled={!isReady || isSending} className={primaryPill()}>
          {purpose === "signup" ? t("mobile.submit") : t("reset.submit")}
          <ArrowCircle />
        </button>
        <button type="button" disabled={!isReady} onClick={onUsePassword} className={textLink()}>
          {t("mobile.usePassword")}
        </button>
        {purpose === "signup" && (
          <p className="text-center text-xs text-faint">{t("mobile.towns")}</p>
        )}
      </form>
      <PolicyLinks />
    </main>
  );
}
