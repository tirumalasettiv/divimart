"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import type { PaymentOption } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatPaise } from "@/lib/format";

/** Offers exactly the options the API returned. Who may pay at the door is never decided here. */
export function PaymentChoice({
  options,
  hasOnlineItems,
  hasCodItems,
  chosen,
  onChoose,
}: {
  options: PaymentOption[];
  hasOnlineItems: boolean;
  hasCodItems: boolean;
  chosen: PaymentOption;
  onChoose: (payAllOnline: boolean) => void;
}) {
  const t = useTranslations("checkout.page");
  return (
    <fieldset>
      <legend className="pt-5 pb-2.5 text-xs font-semibold tracking-[0.1em] text-muted">
        {t("payment")}
      </legend>
      <div className="flex flex-col gap-2.5">
        {options.map((option) => (
          <Choice
            key={String(option.pay_all_online)}
            isChosen={option === chosen}
            onChoose={() => onChoose(option.pay_all_online)}
          >
            {option.pay_all_online ? (
              <>
                <span className="flex justify-between gap-2 text-lg leading-snug font-bold">
                  <span>{t("payAll")}</span>
                  <span>{formatPaise(option.online_payable_paise)}</span>
                </span>
                <span className="text-sm text-muted">{t("payAllHint")}</span>
              </>
            ) : (
              <>
                <span className="text-lg leading-snug font-bold">
                  {hasOnlineItems ? t("paySplit") : t("payCod")}
                </span>
                <span className="text-sm text-muted">
                  {hasOnlineItems ? t("paySplitHint") : t("payCodHint")}
                </span>
                <span className="mt-1 flex flex-col gap-1 border-t border-sand pt-2 text-sm">
                  <span className="flex justify-between gap-2">
                    <span className="text-muted">{t("onlineNow")}</span>
                    <span className="font-semibold">
                      {formatPaise(option.online_payable_paise)}
                    </span>
                  </span>
                  <span className="flex justify-between gap-2">
                    <span className="text-muted">{t("onDelivery")}</span>
                    <span className="font-semibold">{formatPaise(option.cod_payable_paise)}</span>
                  </span>
                </span>
              </>
            )}
          </Choice>
        ))}
      </div>
      {!hasCodItems && <p className="mt-2.5 text-sm text-muted">{t("codOnly")}</p>}
    </fieldset>
  );
}

function Choice({
  isChosen,
  onChoose,
  children,
}: {
  isChosen: boolean;
  onChoose: () => void;
  children: ReactNode;
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer gap-3.5 rounded-[14px] border-[1.5px] border-sand bg-white p-4",
        isChosen && "border-brand",
      )}
    >
      <input
        type="radio"
        name="payment"
        checked={isChosen}
        onChange={onChoose}
        className="mt-0.5 size-5 shrink-0 accent-brand"
      />
      <span className="flex min-w-0 flex-1 flex-col gap-1">{children}</span>
    </label>
  );
}
