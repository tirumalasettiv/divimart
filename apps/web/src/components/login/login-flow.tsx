"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { CodeStep } from "@/components/login/code-step";
import { MobileStep } from "@/components/login/mobile-step";
import { PasswordStep } from "@/components/login/password-step";
import { loadPendingCode, type PendingCode, savePendingCode } from "@/lib/pending-code";

type Step =
  | { name: "mobile"; purpose: "signup" | "reset" }
  | { name: "code"; code: PendingCode }
  | { name: "password"; wasReset: boolean };

export function LoginFlow() {
  const t = useTranslations("login.password");
  const [step, setStep] = useState<Step>({ name: "mobile", purpose: "signup" });

  useEffect(() => {
    const code = loadPendingCode(Date.now());
    // Session storage exists only in the browser, so this cannot be the first render's state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (code) setStep({ name: "code", code });
  }, []);

  function showCode(code: PendingCode) {
    savePendingCode(code);
    setStep({ name: "code", code });
  }

  function leaveCode(next: Step) {
    savePendingCode(null);
    setStep(next);
  }

  switch (step.name) {
    case "mobile":
      return (
        <MobileStep
          key={step.purpose}
          purpose={step.purpose}
          onSent={showCode}
          onUsePassword={() => setStep({ name: "password", wasReset: false })}
        />
      );
    case "code":
      return (
        <CodeStep
          key={step.code.challengeId}
          code={step.code}
          onResent={showCode}
          onBack={() => leaveCode({ name: "mobile", purpose: step.code.purpose })}
          onUsePassword={() => leaveCode({ name: "password", wasReset: false })}
          onReset={() => leaveCode({ name: "password", wasReset: true })}
        />
      );
    case "password":
      return (
        <PasswordStep
          message={step.wasReset ? t("resetDone") : null}
          onSignUp={() => setStep({ name: "mobile", purpose: "signup" })}
          onForgot={() => setStep({ name: "mobile", purpose: "reset" })}
        />
      );
  }
}
