"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useRef, useState } from "react";
import { CodeBoxes } from "@/components/login/code-boxes";
import { sendCode } from "@/components/login/send-code";
import { useEnterShop } from "@/components/login/use-enter-shop";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { primaryPill, textLink } from "@/components/ui/button-class";
import { ArrowLeft } from "@/components/ui/icons";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import { formatCountdown, formatMobile } from "@/lib/format";
import { type PendingCode, savePendingCode } from "@/lib/pending-code";
import { useNow } from "@/lib/use-now";

/** Stored with the account. Change it whenever `login.code.consent` changes meaning. */
const CONSENT_VERSION = "2026-12-poc";

export function CodeStep({
  code,
  onResent,
  onBack,
  onUsePassword,
  onReset,
}: {
  code: PendingCode;
  onResent: (code: PendingCode) => void;
  onBack: () => void;
  onUsePassword: () => void;
  onReset: () => void;
}) {
  const t = useTranslations("login");
  const common = useTranslations("common.action");
  const locale = useLocale();
  const enterShop = useEnterShop();
  const now = useNow(1);
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  // A code works once. If only the password was refused, the next try must not check it again.
  const verified = useRef<string | null>(null);
  const isSignup = code.purpose === "signup";

  const secondsUntil = (at: number) => (now === null ? 0 : Math.ceil((at - now) / 1000));
  const expiresIn = secondsUntil(code.expiresAt);
  const resendIn = secondsUntil(code.resendAt);

  async function verify(): Promise<string | null> {
    if (verified.current) return verified.current;
    const checked = await settle(
      api.POST("/api/v1/auth/otp/verify", { body: { challenge_id: code.challengeId, otp } }),
    );
    if (checked.ok) return (verified.current = checked.data.verification_token);
    setProblem(checked.problem);
    setOtp("");
    return null;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setIsBusy(true);
    setProblem(null);
    const token = await verify();
    if (token && isSignup) {
      const signedUp = await settle(
        api.POST("/api/v1/auth/signup", {
          body: {
            verification_token: token,
            password,
            language: locale,
            consent_version: CONSENT_VERSION,
          },
        }),
      );
      if (signedUp.ok) {
        savePendingCode(null);
        enterShop(signedUp.data);
        return;
      }
      setProblem(signedUp.problem);
    } else if (token) {
      const reset = await settle(
        api.POST("/api/v1/auth/password/reset", {
          body: { verification_token: token, new_password: password },
        }),
      );
      if (reset.ok) {
        onReset();
        return;
      }
      setProblem(reset.problem);
    }
    setIsBusy(false);
  }

  async function resend() {
    setIsBusy(true);
    const sent = await sendCode(code.mobile, code.purpose, locale);
    setIsBusy(false);
    if (sent.ok) onResent(sent.data);
    else setProblem(sent.problem);
  }

  return (
    <main className="flex flex-1 scroll-quiet flex-col px-6 pt-3 pb-6">
      <button
        type="button"
        onClick={onBack}
        aria-label={common("back")}
        className="-ml-2.5 flex size-11 items-center justify-center"
      >
        <ArrowLeft />
      </button>
      <form onSubmit={submit} className="flex flex-1 flex-col gap-5 pt-4">
        <div className="flex flex-col gap-2.5">
          <h1 className="text-3xl font-semibold tracking-tight">{t("code.title")}</h1>
          <p className="text-[15px] leading-normal text-muted">
            {t("code.sentTo", { mobile: formatMobile(`+91${code.mobile}`) })}
          </p>
        </div>
        <CodeBoxes label={t("code.field")} value={otp} onChange={setOtp} />
        <div className="flex min-h-11 items-center justify-between text-sm text-muted">
          <span>
            {expiresIn > 0
              ? t("code.expiresIn", { time: formatCountdown(expiresIn) })
              : now !== null && t("code.expired")}
          </span>
          {resendIn > 0 ? (
            <span>{t("code.resendIn", { time: formatCountdown(resendIn) })}</span>
          ) : (
            <button type="button" onClick={resend} disabled={isBusy} className={textLink()}>
              {t("code.resend")}
            </button>
          )}
        </div>
        <TextField
          label={isSignup ? t("code.newPassword") : t("reset.newPassword")}
          hint={t("code.passwordHint")}
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <Notice problem={problem} />
        <div className="mt-auto flex flex-col gap-3 pt-2">
          {isSignup && <p className="text-xs text-faint">{t("code.consent")}</p>}
          <button
            type="submit"
            disabled={isBusy || otp.length < 6 || password.length < 8}
            className={primaryPill()}
          >
            {t("code.submit")}
            <ArrowCircle />
          </button>
          {isSignup && (
            <p className="text-center text-sm text-muted">
              {t("code.haveAccount")}{" "}
              <button type="button" onClick={onUsePassword} className={textLink("inline min-h-0")}>
                {t("code.logIn")}
              </button>
            </p>
          )}
        </div>
      </form>
    </main>
  );
}
