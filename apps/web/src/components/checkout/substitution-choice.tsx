"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { textLink } from "@/components/ui/button-class";
import { SelectField } from "@/components/ui/select-field";
import type { CartLine, SubstitutionPref } from "@/lib/api/types";
import { nameOf } from "@/lib/local-text";

export type Wishes = Record<string, SubstitutionPref>;

const PREFS = ["replace_similar", "refund"] as const;

/** What to do when an item runs out: one answer for everything, or one for each item. */
export function SubstitutionChoice({
  lines,
  wishes,
  usual,
  onChange,
}: {
  lines: CartLine[];
  wishes: Wishes;
  usual: SubstitutionPref;
  onChange: (wishes: Wishes) => void;
}) {
  const t = useTranslations("checkout.substitutes");
  const locale = useLocale();
  const [isEach, setIsEach] = useState(false);
  const wishOf = (line: CartLine) => wishes[line.variant_id] ?? usual;
  const [first] = lines;

  return (
    <fieldset className="pt-5">
      <legend className="pb-1 text-xs font-semibold tracking-[0.1em] text-muted">
        {t("title")}
      </legend>
      <div className="flex flex-col gap-3">
        {isEach ? (
          lines.map((line) => (
            <PrefField
              key={line.variant_id}
              label={nameOf(line, locale)}
              value={wishOf(line)}
              onChange={(pref) => onChange({ ...wishes, [line.variant_id]: pref })}
            />
          ))
        ) : (
          <PrefField
            label={t("all")}
            value={first ? wishOf(first) : usual}
            onChange={(pref) =>
              onChange(Object.fromEntries(lines.map((line) => [line.variant_id, pref])))
            }
          />
        )}
      </div>
      {!isEach && lines.length > 1 && (
        <button type="button" onClick={() => setIsEach(true)} className={textLink()}>
          {t("each")}
        </button>
      )}
      <p className="pt-1 text-sm text-muted">{t("hint")}</p>
    </fieldset>
  );
}

export function PrefField({
  label,
  value,
  disabled,
  onChange,
}: {
  label: string;
  value: SubstitutionPref;
  disabled?: boolean;
  onChange: (pref: SubstitutionPref) => void;
}) {
  const t = useTranslations("checkout.substitutes");
  return (
    <SelectField
      label={label}
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(PREFS.find((pref) => pref === event.target.value) ?? "refund")}
    >
      {PREFS.map((pref) => (
        <option key={pref} value={pref}>
          {t(pref)}
        </option>
      ))}
    </SelectField>
  );
}
