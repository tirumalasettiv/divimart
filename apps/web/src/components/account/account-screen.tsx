"use client";

import { useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { AddressBook } from "@/components/checkout/address-book";
import { PrefField } from "@/components/checkout/substitution-choice";
import { LogOut } from "@/components/layout/log-out";
import { PageTitle } from "@/components/layout/page-title";
import { PolicyLinks } from "@/components/layout/policy-links";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { SubstitutionPref } from "@/lib/api/types";
import { endSession } from "@/lib/api/session";
import { formatMobile } from "@/lib/format";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";

const loadMe = () => settle(api.GET("/api/v1/me"));

export function AccountScreen() {
  const t = useTranslations("account.page");
  const { result, reload } = useLoaded(loadMe);
  return (
    <>
      <PageTitle title={t("title")} backTo="/" />
      <main className="flex-1 scroll-quiet px-5 pt-4 pb-27">
        {result === null && <Loading rows={2} />}
        {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
        {result?.ok && (
          <p className="pb-5">
            <span className="block text-sm text-muted">{t("mobile")}</span>
            <span className="text-xl font-semibold">{formatMobile(result.data.mobile)}</span>
          </p>
        )}
        <h2 className="pb-2 text-lg font-bold">{t("addresses")}</h2>
        <AddressBook />
        <h2 className="pt-6 text-lg font-bold">{t("weekly")}</h2>
        <Link href="/weekly-order" className={textLink()}>
          {t("weeklyOpen")}
        </Link>
        {result?.ok && <UsualWish saved={result.data.substitution_default} />}
        <h2 className="pt-6 text-lg font-bold">{t("policies")}</h2>
        <PolicyLinks />
        <LogOut />
        <DeleteAccount />
      </main>
    </>
  );
}

function UsualWish({ saved }: { saved: SubstitutionPref }) {
  const t = useTranslations("account.page");
  const { run, problem, isBusy } = useAction();
  const [pref, setPref] = useState(saved);
  return (
    <div className="pt-6">
      <PrefField
        label={t("runsOut")}
        value={pref}
        disabled={isBusy}
        onChange={(chosen) =>
          run(
            () => settle(api.PATCH("/api/v1/me", { body: { substitution_default: chosen } })),
            () => setPref(chosen),
          )
        }
      />
      <Notice problem={problem} />
    </div>
  );
}

function DeleteAccount() {
  const t = useTranslations("account.page");
  const { run, problem, isBusy } = useAction();
  const [isAsking, setIsAsking] = useState(false);
  const [password, setPassword] = useState("");

  async function remove(event: FormEvent) {
    event.preventDefault();
    await run(
      () => settle(api.POST("/api/v1/me/delete-account", { body: { password } })),
      () => void endSession(),
    );
  }

  return (
    <>
      <button type="button" onClick={() => setIsAsking(true)} className={textLink("text-muted")}>
        {t("delete")}
      </button>
      {isAsking && (
        <Sheet title={t("deleteTitle")} onClose={() => setIsAsking(false)}>
          <form onSubmit={remove} className="flex flex-col gap-3">
            <p className="text-[15px] text-muted">{t("deleteHint")}</p>
            <TextField
              label={t("password")}
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <Notice problem={problem} />
            <button
              type="submit"
              disabled={isBusy || !password}
              className={outlinePill("border-brand text-brand")}
            >
              {t("deleteYes")}
            </button>
            <button type="button" onClick={() => setIsAsking(false)} className={outlinePill()}>
              {t("keep")}
            </button>
          </form>
        </Sheet>
      )}
    </>
  );
}
