import { expect, test } from "vitest";
import { timeLeft } from "@/lib/countdown";

const CUTOFF = "2026-12-25T11:30:00Z";
const at = (time: string) => timeLeft(CUTOFF, Date.parse(time));

test("counts days and hours, then hours and minutes", () => {
  expect(at("2026-12-20T03:20:00Z")).toEqual({ kind: "days", days: 5, hours: 8 });
  expect(at("2026-12-25T06:18:00Z")).toEqual({ kind: "hours", hours: 5, minutes: 12 });
});

test("closes when the cutoff passes, not a minute before", () => {
  expect(at("2026-12-25T11:29:30Z")).toEqual({ kind: "hours", hours: 0, minutes: 0 });
  expect(at("2026-12-25T11:30:01Z")).toEqual({ kind: "closed" });
});
