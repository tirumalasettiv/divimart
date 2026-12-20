"use client";

import { useCallback, useRef } from "react";

/**
 * The Idempotency-Key for a money request. A repeat of the same request, such as a double tap or a
 * retry after a lost reply, gets the same key, so the API does it once.
 */
export function useIntentKey() {
  const intent = useRef<{ request: string; key: string } | null>(null);
  return useCallback((request: object) => {
    const text = JSON.stringify(request);
    if (intent.current?.request !== text) {
      intent.current = { request: text, key: crypto.randomUUID() };
    }
    return intent.current.key;
  }, []);
}
