"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { outlinePill, primaryPill } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { StartedPayment } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";

/** Stands where Razorpay Checkout will open. It says plainly that no money moves. */
export function TestPaymentSheet({
  payment,
  onPaid,
  onClose,
}: {
  payment: StartedPayment;
  onPaid: () => void;
  onClose: () => void;
}) {
  const t = useTranslations("checkout.testPayment");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function simulate(outcome: "captured" | "failed") {
    setIsBusy(true);
    const result = await settle(
      api.POST("/api/v1/dev/payments/simulate", {
        body: { razorpay_order_id: payment.razorpay_order_id, outcome },
      }),
    );
    if (!result.ok) {
      setIsBusy(false);
      setProblem(result.problem);
    } else if (outcome === "captured") onPaid();
    else onClose();
  }

  return (
    <Sheet title={t("title")} subtitle={t("hint")} onClose={onClose}>
      <div className="flex flex-col gap-3 pt-4">
        <Notice problem={problem} />
        <button
          type="button"
          disabled={isBusy}
          onClick={() => simulate("captured")}
          className={primaryPill()}
        >
          {t("pay", { amount: formatPaise(payment.amount_paise) })}
          <ArrowCircle />
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => simulate("failed")}
          className={outlinePill()}
        >
          {t("fail")}
        </button>
      </div>
    </Sheet>
  );
}
