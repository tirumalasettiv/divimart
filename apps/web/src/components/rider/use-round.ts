"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { Round } from "@/lib/api/types";
import { flushOutbox, type OutboxEntry, type Refusal } from "@/lib/offline/outbox";
import { forgetRound, loadRound, outbox, saveRound } from "@/lib/offline/phone-store";
import { sender } from "@/lib/offline/send";

const TRY_AGAIN_MS = 30_000;

type State = {
  round: Round | null;
  waiting: OutboxEntry[];
  refusals: Refusal[];
  isOffline: boolean;
  isLoading: boolean;
  problem: Problem | null;
};

const START: State = {
  round: null,
  waiting: [],
  refusals: [],
  isOffline: false,
  isLoading: true,
  problem: null,
};

/** The round as the API has it, or as this phone last saw it, plus what still has to be sent. */
export function useRound() {
  const [state, setState] = useState(START);
  const syncing = useRef<Promise<void> | null>(null);

  const syncOnce = useCallback(async () => {
    const refused = await flushOutbox(outbox, sender);
    const answer = await settle(api.GET("/api/v1/rider/batches/current"));
    let round: Round | null = null;
    if (answer.ok) {
      round = answer.data ?? null;
      await (round ? saveRound(round) : forgetRound());
    } else {
      round = (await loadRound()) ?? null;
    }
    const waiting = await outbox.list();
    const isOffline = !answer.ok && answer.problem.status === 0;
    setState((before) => ({
      round,
      waiting,
      refusals: [...before.refusals, ...refused],
      isOffline,
      isLoading: false,
      problem: answer.ok || isOffline ? null : answer.problem,
    }));
  }, []);

  /** One at a time: a second call while one is running waits for that one. */
  const sync = useCallback(() => {
    syncing.current ??= syncOnce().finally(() => {
      syncing.current = null;
    });
    return syncing.current;
  }, [syncOnce]);

  useEffect(() => {
    // What the phone already has is shown at once; the network may take its time.
    void Promise.all([loadRound(), outbox.list()]).then(([round, waiting]) => {
      if (round) setState((before) => ({ ...before, round, waiting, isLoading: false }));
      void sync();
    });
    const again = () => void sync();
    const timer = setInterval(again, TRY_AGAIN_MS);
    window.addEventListener("online", again);
    return () => {
      clearInterval(timer);
      window.removeEventListener("online", again);
    };
  }, [sync]);

  async function record(entry: OutboxEntry) {
    await outbox.add(entry);
    const waiting = await outbox.list();
    setState((before) => ({ ...before, waiting }));
    void sync().then(sync);
  }

  const dismiss = (stopId: string) =>
    setState((before) => ({
      ...before,
      refusals: before.refusals.filter((refusal) => refusal.stopId !== stopId),
    }));

  return { ...state, sync, record, dismiss };
}
