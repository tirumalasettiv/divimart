"use client";

import { useSyncExternalStore } from "react";

function subscribe(onTick: () => void) {
  const timer = setInterval(onTick, 1000);
  return () => clearInterval(timer);
}

/**
 * The time now in milliseconds, moving in steps of `everySeconds`. Null while the server renders,
 * because its clock and the phone's would disagree.
 */
export function useNow(everySeconds: number): number | null {
  const step = everySeconds * 1000;
  return useSyncExternalStore(
    subscribe,
    () => Math.floor(Date.now() / step) * step,
    () => null,
  );
}
