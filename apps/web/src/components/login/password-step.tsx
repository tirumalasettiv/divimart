"use client";

import { useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { parseMobile } from "@/components/login/send-code";
import { useEnterShop } from "@/components/login/use-enter-shop";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { primaryPill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";

export function PasswordStep({
  message,
  onSignUp,
  onForgot,
}: {
  message: string | null;
  onSignUp: () => void;
  onForgot: () => void;
}) {
  const t = useTranslations("login");
  const enterShop = useEnterShop();
  const [typed, setTyped] = useState("");
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const mobile = parseMobile(typed);
    if (!mobile) {
      setProblem({ code: "invalid_mobile", title: t("mobile.invalid"), status: 0 });
      return;
    }
    setIsBusy(true);
    const loggedIn = await settle(api.POST("/api/v1/auth/login", { body: { mobile, password } }));
    if (loggedIn.ok) {
      enterShop(loggedIn.data);
      return;
    }
    setIsBusy(false);
    setProblem(loggedIn.problem);
  }

  return (
    <main className="flex flex-1 scroll-quiet flex-col px-6 pt-8 pb-6">
      <div className="flex flex-col gap-2.5">
        <h1 className="text-3xl font-semibold tracking-tight">{t("password.title")}</h1>
        <p className="text-[15px] text-muted">{t("password.hint")}</p>
        {message && (
          <p role="status" className="rounded-2xl bg-leaf-soft px-4 py-3 text-sm text-leaf">
            {message}
          </p>
        )}
      </div>
      <form onSubmit={submit} noValidate className="flex flex-1 flex-col gap-5 pt-8">
        <TextField
          label={t("mobile.field")}
          prefix="+91"
          type="tel"
          inputMode="numeric"
          autoComplete="username"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
        <TextField
          label={t("password.field")}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <button type="button" onClick={onForgot} className={textLink("self-start")}>
          {t("password.forgot")}
        </button>
        <div className="mt-auto flex flex-col gap-3">
          <Notice problem={problem} />
          <button type="submit" disabled={isBusy || !password} className={primaryPill()}>
            {t("password.submit")}
            <ArrowCircle />
          </button>
          <button type="button" onClick={onSignUp} className={textLink()}>
            {t("password.newHere")}
          </button>
        </div>
      </form>
    </main>
  );
}
