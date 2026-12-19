import { defineRouting } from "next-intl/routing";

// Telugu ("te") joins this list when its translations ship (P3-I18N-01).
export const routing = defineRouting({
  locales: ["en"],
  defaultLocale: "en",
  localePrefix: "as-needed",
});
