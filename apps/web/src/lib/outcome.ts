import type { RiderOutcome, RoundStop } from "@/lib/api/types";
import { parseRupees } from "@/lib/format";

/** What is typed at the door, before it becomes a request. */
export type OutcomeDraft = {
  result: RiderOutcome["result"];
  reason: string;
  rejected: Record<string, number>;
  mode: "cash" | "upi";
  amount: string;
  shortReason: string;
  signer: string;
};

export const emptyDraft = (stop: RoundStop): OutcomeDraft => ({
  result: "delivered",
  reason: "",
  rejected: {},
  mode: "cash",
  amount: "",
  shortReason: "",
  signer: stop.recipient_name,
});

/** The part of the request that is the same on the rider's phone and from the paper sheet. */
export function outcomeFields(draft: OutcomeDraft) {
  if (draft.result === "failed") {
    return {
      result: draft.result,
      failure_reason: draft.reason.trim(),
      rejected: [],
      cod_collected_paise: 0,
    };
  }
  const collected = parseRupees(draft.amount) ?? 0;
  return {
    result: draft.result,
    rejected: Object.entries(draft.rejected)
      .filter(([, qty]) => qty > 0)
      .map(([item_id, rejected_qty]) => ({ item_id, rejected_qty })),
    cod_collected_paise: collected,
    cod_mode: collected ? draft.mode : null,
    cod_short_reason: draft.shortReason.trim() || null,
    signer_name: draft.signer.trim(),
  };
}

export function isDraftComplete(draft: OutcomeDraft, stop: RoundStop): boolean {
  if (draft.result === "failed") return draft.reason.trim() !== "";
  const hasAmount = stop.cod_due_paise === 0 || parseRupees(draft.amount) !== null;
  return hasAmount && draft.signer.trim() !== "";
}
