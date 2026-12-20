import type { Order } from "@/lib/api/types";

export const ORDER_STEPS = ["placed", "closes", "packed", "out", "delivered"] as const;
export type OrderStep = (typeof ORDER_STEPS)[number];
export type StepState = "done" | "current" | "next";

/** Which step an order is on. Orders that stopped (unpaid, cancelled, failed) have no steps. */
const CURRENT: Partial<Record<Order["status"], number>> = {
  confirmed: 1,
  locked: 2,
  packed: 3,
  out_for_delivery: 4,
  delivered: 5,
  partially_delivered: 5,
};

export function orderSteps(
  status: Order["status"],
): { step: OrderStep; state: StepState }[] | null {
  const current = CURRENT[status];
  if (current === undefined) return null;
  return ORDER_STEPS.map((step, index) => ({
    step,
    state: index < current ? "done" : index === current ? "current" : "next",
  }));
}

/** The day before, as YYYY-MM-DD. */
export function dayBefore(date: string): string {
  return new Date(Date.parse(`${date}T00:00:00Z`) - 86_400_000).toISOString().slice(0, 10);
}
