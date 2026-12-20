import type { Problem, Result } from "@/lib/api/result";
import type { RiderOutcome } from "@/lib/api/types";

/** One stop recorded at the door, kept on the phone until the API has it. */
export type OutboxEntry = {
  stopId: string;
  orderNumber: string;
  /** Chosen once, so sending the same entry again changes nothing. */
  key: string;
  outcome: RiderOutcome;
  pictures: { id: string; kind: "signature" | "delivery_photo"; file: Blob }[];
};

export type OutboxStore = {
  list: () => Promise<OutboxEntry[]>;
  remove: (stopId: string) => Promise<void>;
};

export type Sender = {
  picture: (picture: OutboxEntry["pictures"][number]) => Promise<Result<unknown>>;
  outcome: (entry: OutboxEntry) => Promise<Result<unknown>>;
};

export type Refusal = { stopId: string; orderNumber: string; problem: Problem };

/** Worth trying again later: no signal, a busy server, or a sign-in that has run out. */
const isPassing = ({ status }: Problem) => status === 0 || status === 401 || status >= 500;

async function sendOne(entry: OutboxEntry, sender: Sender): Promise<Result<unknown>> {
  // The pictures first: the API accepts a delivery only with its proof in place.
  for (const picture of entry.pictures) {
    const sent = await sender.picture(picture);
    if (!sent.ok) return sent;
  }
  return sender.outcome(entry);
}

/**
 * Sends what is waiting, oldest first, and stops at the first sign of no signal. An entry leaves the
 * phone once the API has taken it, or has refused it for good, and then the rider is told why.
 */
export async function flushOutbox(store: OutboxStore, sender: Sender): Promise<Refusal[]> {
  const refusals: Refusal[] = [];
  const waiting = await store.list();
  waiting.sort((a, b) => a.outcome.recorded_at.localeCompare(b.outcome.recorded_at));
  for (const entry of waiting) {
    const sent = await sendOne(entry, sender);
    if (!sent.ok && isPassing(sent.problem)) break;
    await store.remove(entry.stopId);
    if (!sent.ok) {
      refusals.push({
        stopId: entry.stopId,
        orderNumber: entry.orderNumber,
        problem: sent.problem,
      });
    }
  }
  return refusals;
}
