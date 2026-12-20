export const OFFLINE_URL = "/~offline";

/** The rider's screen with no data in it. Opened without signal, it reads the phone's own copy. */
export const RIDER_SHELLS = { en: "/~rider", te: "/te/~rider" } as const;

export function offlinePageFor(pathname: string): string {
  if (/^\/te\/rider(?=\/|$)/.test(pathname)) return RIDER_SHELLS.te;
  if (/^\/rider(?=\/|$)/.test(pathname)) return RIDER_SHELLS.en;
  return OFFLINE_URL;
}
