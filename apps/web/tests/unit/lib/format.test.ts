import { describe, expect, test } from "vitest";
import {
  formatCountdown,
  formatDate,
  formatDay,
  formatDayTime,
  formatMobile,
  formatPaise,
  formatWeekday,
  parseRupees,
  rupeesField,
} from "@/lib/format";

test.each([
  [0, "₹0"],
  [34000, "₹340"],
  [1850, "₹18.50"],
  [152500, "₹1,525"],
  [12345678, "₹1,23,456.78"],
])("%i paise reads %s", (paise, text) => {
  expect(formatPaise(paise)).toBe(text);
});

describe("dates are India's, whatever the phone is set to", () => {
  test("a cutoff in UTC shows as 5 PM", () => {
    expect(formatDayTime("2026-12-25T11:30:00Z", "en")).toBe("Fri 25 Dec, 5:00 PM");
  });

  test("a late evening in UTC is already the next day", () => {
    expect(formatDay("2026-12-26T20:00:00Z", "en")).toBe("Sun 27 Dec");
  });

  test("a delivery date never slips to the day before", () => {
    expect(formatDay("2026-12-27", "en")).toBe("Sun 27 Dec");
    expect(formatWeekday("2026-12-27", "en")).toBe("Sunday");
    expect(formatDate("2026-12-27", "en")).toBe("27 Dec");
  });

  test("Telugu names the days in Telugu", () => {
    expect(formatDay("2026-12-27", "te")).toBe("ఆది 27 డిసెం");
    expect(formatWeekday("2026-12-27", "te")).toBe("ఆదివారం");
  });
});

test("a mobile number is easy to read back", () => {
  expect(formatMobile("+919876543210")).toBe("+91 98765 43210");
});

test.each([
  [278, "4:38"],
  [5, "0:05"],
  [-3, "0:00"],
])("%i seconds reads %s", (seconds, text) => {
  expect(formatCountdown(seconds)).toBe(text);
});

test.each([
  ["18", 1800],
  ["18.5", 1850],
  [" 1525.05 ", 152505],
  ["0.07", 7],
  ["", null],
  ["1,525", null],
  ["-5", null],
  ["1.005", null],
])("the amount typed as %j is %j paise", (typed, paise) => {
  expect(parseRupees(typed)).toBe(paise);
});

test("an amount goes into a field the way it is typed", () => {
  expect([30000, 1850, 7].map(rupeesField)).toEqual(["300", "18.50", "0.07"]);
});
