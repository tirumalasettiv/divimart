import type { OtpPurpose } from "@/lib/api/types";

/** A code that has been sent and not used yet. Never holds the code itself. */
export type PendingCode = {
  mobile: string;
  purpose: OtpPurpose;
  challengeId: string;
  expiresAt: number;
  resendAt: number;
};

const KEY = "divimart.pendingCode";

/** Kept for this tab, so changing the language or reloading does not cost the customer a new SMS. */
export function savePendingCode(code: PendingCode | null) {
  if (code) sessionStorage.setItem(KEY, JSON.stringify(code));
  else sessionStorage.removeItem(KEY);
}

export function loadPendingCode(now: number): PendingCode | null {
  const saved = sessionStorage.getItem(KEY);
  if (!saved) return null;
  const code = JSON.parse(saved) as PendingCode;
  return code.expiresAt > now ? code : null;
}
