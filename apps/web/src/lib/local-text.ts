import type { Locale } from "next-intl";

type Named = { name_en: string; name_te: string };
type Packed = { pack_label_en: string; pack_label_te: string };
type Noted = { note_en: string | null; note_te: string | null };
type Village = { village_en: string; village_te: string };

export const nameOf = (item: Named, locale: Locale) =>
  locale === "te" ? item.name_te : item.name_en;

export const villageOf = (area: Village, locale: Locale) =>
  locale === "te" ? area.village_te : area.village_en;

/** "5 kg bag · Raw, aged 1 year" */
export function packOf(item: Packed & Partial<Noted>, locale: Locale): string {
  const [label, note] =
    locale === "te" ? [item.pack_label_te, item.note_te] : [item.pack_label_en, item.note_en];
  return note ? `${label} · ${note}` : label;
}
