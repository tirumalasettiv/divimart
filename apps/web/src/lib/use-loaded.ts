"use client";

import { useCallback, useEffect, useState } from "react";
import type { Result } from "@/lib/api/result";

/** Loads once when the screen opens. `load` must keep its identity between renders. */
export function useLoaded<T>(load: () => Promise<Result<T>>) {
  const [result, setResult] = useState<Result<T> | null>(null);
  const reload = useCallback(async () => setResult(await load()), [load]);

  useEffect(() => {
    let isCurrent = true;
    void load().then((loaded) => {
      if (isCurrent) setResult(loaded);
    });
    return () => {
      isCurrent = false;
    };
  }, [load]);

  return { result, reload };
}
