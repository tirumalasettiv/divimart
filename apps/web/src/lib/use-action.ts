"use client";

import { useState } from "react";
import type { Problem, Result } from "@/lib/api/result";

/** Runs one request at a time and keeps the API's words when it refuses. */
export function useAction() {
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function run<T>(request: () => Promise<Result<T>>, onDone?: (data: T) => void) {
    setIsBusy(true);
    const result = await request();
    setIsBusy(false);
    setProblem(result.ok ? null : result.problem);
    if (result.ok) onDone?.(result.data);
    return result.ok;
  }

  return { run, problem, isBusy };
}
