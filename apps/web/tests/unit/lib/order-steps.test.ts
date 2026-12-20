import { expect, test } from "vitest";
import { dayBefore, orderSteps } from "@/lib/order-steps";

const states = (status: Parameters<typeof orderSteps>[0]) =>
  orderSteps(status)?.map(({ state }) => state);

test("an order moves through the five steps", () => {
  expect(states("confirmed")).toEqual(["done", "current", "next", "next", "next"]);
  expect(states("out_for_delivery")).toEqual(["done", "done", "done", "done", "current"]);
  expect(states("delivered")).toEqual(["done", "done", "done", "done", "done"]);
});

test.each(["pending_payment", "payment_expired", "cancelled", "failed"] as const)(
  "an order that is %s shows no steps",
  (status) => {
    expect(orderSteps(status)).toBeNull();
  },
);

test("packing is the day before delivery, across a month end too", () => {
  expect(dayBefore("2027-01-01")).toBe("2026-12-31");
});
