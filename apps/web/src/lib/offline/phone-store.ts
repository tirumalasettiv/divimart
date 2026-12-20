import type { Round } from "@/lib/api/types";
import type { OutboxEntry } from "@/lib/offline/outbox";

/**
 * The rider's own copy of the round, and what is waiting to be sent, in this phone's IndexedDB. It
 * holds names and addresses, so it is emptied on signing out and once the round is over.
 */
const DATABASE = "divimart-rider";
const ROUND_KEY = "current";

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DATABASE, 1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore("round");
      request.result.createObjectStore("outbox", { keyPath: "stopId" });
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function run<T>(
  table: "round" | "outbox",
  mode: IDBTransactionMode,
  work: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  const database = await open();
  try {
    return await new Promise<T>((resolve, reject) => {
      const transaction = database.transaction(table, mode);
      const request = work(transaction.objectStore(table));
      // Waits for the transaction, not only the request: until then nothing is safely stored.
      transaction.oncomplete = () => resolve(request.result);
      transaction.onerror = transaction.onabort = () => reject(transaction.error);
    });
  } finally {
    database.close();
  }
}

export const saveRound = (round: Round) =>
  run("round", "readwrite", (store) => store.put(round, ROUND_KEY));

export const loadRound = () =>
  run<Round | undefined>("round", "readonly", (store) => store.get(ROUND_KEY));

export const forgetRound = () => run("round", "readwrite", (store) => store.clear());

export const outbox = {
  add: (entry: OutboxEntry) => run("outbox", "readwrite", (store) => store.put(entry)),
  list: () => run<OutboxEntry[]>("outbox", "readonly", (store) => store.getAll()),
  remove: async (stopId: string) => {
    await run("outbox", "readwrite", (store) => store.delete(stopId));
  },
};
