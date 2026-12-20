"use client";

import { useSyncExternalStore } from "react";

const never = () => () => {};

/**
 * False until this page's code is running. On a slow connection the page can be seen and tapped
 * before that, and a form sent then would only reload the page.
 */
export function useIsReady(): boolean {
  return useSyncExternalStore(
    never,
    () => true,
    () => false,
  );
}
