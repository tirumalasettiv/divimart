"use client";

import { useRouter } from "@/i18n/navigation";
import { setAccessToken } from "@/lib/api/session";

/** Keeps the new access token in memory and opens the shop. */
export function useEnterShop() {
  const router = useRouter();
  return ({ access_token }: { access_token: string }) => {
    setAccessToken(access_token);
    router.replace("/");
  };
}
