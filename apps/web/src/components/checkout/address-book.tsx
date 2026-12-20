"use client";

import { useLocale, useTranslations } from "next-intl";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { Address } from "@/lib/api/types";
import { villageOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";

const loadAddresses = () => settle(api.GET("/api/v1/me/addresses"));

/** The default address is the one checkout delivers to. `onChosen` is told after it changes. */
export function AddressBook({ onChosen }: { onChosen?: () => void }) {
  const t = useTranslations("checkout.address");
  const locale = useLocale();
  const { result, reload } = useLoaded(loadAddresses);
  const { run, problem, isBusy } = useAction();

  if (result === null) return <Loading rows={2} />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;

  const path = (address: Address) => ({ params: { path: { address_id: address.id } } });
  return (
    <div className="flex flex-col gap-3">
      {result.data.map((address) => (
        <article key={address.id} className="rounded-2xl border border-sand bg-white p-4">
          <p className="font-semibold">{address.recipient_name}</p>
          <p className="text-[15px]">
            {[address.line1, address.landmark, villageOf(address.area, locale)]
              .filter(Boolean)
              .join(", ")}{" "}
            {address.area.pincode}
          </p>
          <div className="flex flex-wrap items-center gap-x-5">
            {address.is_default ? (
              <span className="text-sm font-semibold text-leaf">{t("current")}</span>
            ) : (
              <button
                type="button"
                disabled={isBusy}
                onClick={() =>
                  run(
                    () =>
                      settle(api.POST("/api/v1/me/addresses/{address_id}/default", path(address))),
                    () => {
                      void reload();
                      onChosen?.();
                    },
                  )
                }
                className={textLink()}
              >
                {t("deliverHere")}
              </button>
            )}
            <Link href={`/checkout/address?id=${address.id}`} className={textLink()}>
              {t("edit")}
            </Link>
            <button
              type="button"
              disabled={isBusy}
              onClick={() =>
                run(
                  () => settle(api.DELETE("/api/v1/me/addresses/{address_id}", path(address))),
                  () => void reload(),
                )
              }
              className={textLink("text-muted")}
            >
              {t("delete")}
            </button>
          </div>
        </article>
      ))}
      <Notice problem={problem} />
      <Link href="/checkout/address" className={outlinePill()}>
        {t("add")}
      </Link>
    </div>
  );
}
