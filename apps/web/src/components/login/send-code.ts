import type { Locale } from "next-intl";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { OtpPurpose } from "@/lib/api/types";
import type { PendingCode } from "@/lib/pending-code";

export async function sendCode(
  mobile: string,
  purpose: OtpPurpose,
  language: Locale,
): Promise<Result<PendingCode>> {
  const sent = await settle(api.POST("/api/v1/auth/otp", { body: { mobile, purpose, language } }));
  if (!sent.ok) return sent;
  const now = Date.now();
  return {
    ok: true,
    data: {
      mobile,
      purpose,
      challengeId: sent.data.challenge_id,
      expiresAt: now + sent.data.expires_in_seconds * 1000,
      resendAt: now + sent.data.resend_after_seconds * 1000,
    },
  };
}

/** The ten digits, or null if this is not an Indian mobile number. */
export function parseMobile(typed: string): string | null {
  const digits = typed.replace(/[\s-]/g, "").replace(/^(\+91|0)/, "");
  return /^[6-9]\d{9}$/.test(digits) ? digits : null;
}
