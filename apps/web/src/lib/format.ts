import type { Locale } from "next-intl";

// Every amount and date the customer reads is written here. Amounts arrive as whole paise, times as
// UTC, and both are shown the Indian way whatever the phone is set to.
const TIME_ZONE = "Asia/Kolkata";

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
});
const rupeesAndPaise = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });

/** ₹1,525, or ₹18.50 when there are paise. */
export function formatPaise(paise: number): string {
  return (paise % 100 === 0 ? rupees : rupeesAndPaise).format(paise / 100);
}

/** "18.5" typed by an admin becomes 1850. Null when it is not an amount. */
export function parseRupees(typed: string): number | null {
  const match = /^(\d{1,7})(?:\.(\d{1,2}))?$/.exec(typed.trim());
  if (!match) return null;
  return Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
}

/** 1850 becomes "18.50", for an amount field. */
export const rupeesField = (paise: number) =>
  paise % 100 === 0 ? String(paise / 100) : (paise / 100).toFixed(2);

function parts(at: string, locale: Locale, options: Intl.DateTimeFormatOptions) {
  const language = locale === "te" ? "te" : "en-US";
  // A date without a time means that day in India, so noon UTC keeps it on the same day.
  const date = new Date(at.length === 10 ? `${at}T12:00:00Z` : at);
  const found = new Intl.DateTimeFormat(language, { ...options, timeZone: TIME_ZONE })
    .formatToParts(date)
    .map((part) => [part.type, part.value]);
  return Object.fromEntries(found) as Partial<Record<Intl.DateTimeFormatPartTypes, string>>;
}

/** Sun 27 Dec */
export function formatDay(at: string, locale: Locale): string {
  const p = parts(at, locale, { weekday: "short", day: "numeric", month: "short" });
  return `${p.weekday} ${p.day} ${p.month}`;
}

/** 27 Dec */
export function formatDate(at: string, locale: Locale): string {
  const p = parts(at, locale, { day: "numeric", month: "short" });
  return `${p.day} ${p.month}`;
}

/** Sunday */
export function formatWeekday(at: string, locale: Locale): string {
  return parts(at, locale, { weekday: "long" }).weekday ?? "";
}

/** 5:00 PM */
export function formatTime(at: string, locale: Locale): string {
  const p = parts(at, locale, { hour: "numeric", minute: "2-digit", hour12: true });
  return `${p.hour}:${p.minute} ${p.dayPeriod}`;
}

/** Fri 25 Dec, 5:00 PM */
export function formatDayTime(at: string, locale: Locale): string {
  return `${formatDay(at, locale)}, ${formatTime(at, locale)}`;
}

/** +91 98765 43210 */
export function formatMobile(e164: string): string {
  return e164.replace(/^\+91(\d{5})(\d{5})$/, "+91 $1 $2");
}

/** 4:38 */
export function formatCountdown(seconds: number): string {
  const left = Math.max(0, seconds);
  return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
}
