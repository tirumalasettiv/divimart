"use client";

import { type ReactNode, useState } from "react";
import { TestPaymentSheet } from "@/components/checkout/test-payment-sheet";
import { useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { StartedPayment } from "@/lib/api/types";
import { useIntentKey } from "@/lib/use-intent-key";

/**
 * Pays the online part of an order. What happens here never decides that an order is paid: the next
 * screen waits for the API to say so, once the payment provider's webhook has reached it.
 */
export function usePayment(onAbandon?: (orderId: string) => void) {
  const router = useRouter();
  const keyFor = useIntentKey();
  const [open, setOpen] = useState<{ orderId: string; payment: StartedPayment } | null>(null);

  async function start(orderId: string): Promise<Problem | null> {
    const body = { order_id: orderId };
    const started = await settle(
      api.POST("/api/v1/payments/razorpay/order", {
        body,
        params: { header: { "Idempotency-Key": keyFor(body) } },
      }),
    );
    if (!started.ok) return started.problem;
    setOpen({ orderId, payment: started.data });
    return null;
  }

  const sheet: ReactNode = open && (
    <TestPaymentSheet
      payment={open.payment}
      onPaid={() => router.replace(`/orders/${open.orderId}/confirmed`)}
      onClose={() => {
        setOpen(null);
        onAbandon?.(open.orderId);
      }}
    />
  );
  return { start, sheet };
}
