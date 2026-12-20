import { forgetRound } from "@/lib/offline/phone-store";

/**
 * The access token lives only in this module's memory. The refresh token is in a cookie that scripts
 * cannot read, so a page reload starts by trading it for a new access token.
 */
let accessToken: string | null = null;
let refreshing: Promise<string | null> | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

async function requestToken(): Promise<string | null> {
  const response = await fetch("/api/v1/auth/refresh", { method: "POST" });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("the API did not answer");
  return ((await response.json()) as { access_token: string }).access_token;
}

/** Null means signed out. Throws when the API cannot be reached, which is not the same thing. */
export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= requestToken()
    .then((token) => (accessToken = token))
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export async function getAccessToken(): Promise<string | null> {
  return accessToken ?? (await refreshAccessToken());
}

/** Clears the cookies and starts again. Until they are gone, the server sends /login back home. */
export async function endSession() {
  await fetch("/api/v1/auth/logout", { method: "POST" });
  // A rider's round holds customers' addresses. Outcomes not sent yet stay: they are the only copy.
  if ("indexedDB" in globalThis) await forgetRound().catch(() => undefined);
  // A full page load, so nothing of this customer stays in memory.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign("/login");
}
