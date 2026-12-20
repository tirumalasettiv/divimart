import { expect, test } from "vitest";
import type { Result } from "@/lib/api/result";
import { flushOutbox, type OutboxEntry, type Sender } from "@/lib/offline/outbox";

const OK: Result<null> = { ok: true, data: null };
const refuse = (status: number, code = "x"): Result<null> => ({
  ok: false,
  problem: { status, code, title: code },
});

const entry = (stopId: string, minute: number): OutboxEntry => ({
  stopId,
  orderNumber: `DM-${stopId}`,
  key: `key-${stopId}`,
  outcome: {
    result: "delivered",
    rejected: [],
    cod_collected_paise: 0,
    recorded_at: `2026-12-27T06:${minute}:00.000Z`,
  },
  pictures: [
    { id: `photo-${stopId}`, kind: "delivery_photo", file: new Blob() },
    { id: `sign-${stopId}`, kind: "signature", file: new Blob() },
  ],
});

/** A phone with these entries, and a server that answers `reply` for the named thing. */
function phone(entries: OutboxEntry[], reply: Record<string, Result<null>> = {}) {
  const kept = new Map(entries.map((item) => [item.stopId, item]));
  const sent: string[] = [];
  const answer = (name: string) => {
    sent.push(name);
    return Promise.resolve(reply[name] ?? OK);
  };
  const sender: Sender = {
    picture: ({ id }) => answer(id),
    outcome: ({ key }) => answer(key),
  };
  const store = {
    list: async () => [...kept.values()],
    remove: async (stopId: string) => void kept.delete(stopId),
  };
  return { sent, kept, reply, flush: () => flushOutbox(store, sender) };
}

test("outcomes go out in the order they were recorded, each after its pictures", async () => {
  const { sent, kept, flush } = phone([entry("b", 20), entry("a", 10)]);

  expect(await flush()).toEqual([]);

  expect(sent).toEqual(["photo-a", "sign-a", "key-a", "photo-b", "sign-b", "key-b"]);
  expect(kept.size).toBe(0);
});

test.each([
  ["no signal", 0],
  ["a busy server", 503],
  ["a sign-in that ran out", 401],
])("%s keeps everything for the next try", async (_name, status) => {
  const { sent, kept, reply, flush } = phone([entry("a", 10), entry("b", 20)], {
    "sign-a": refuse(status),
  });

  expect(await flush()).toEqual([]);
  expect(sent).toEqual(["photo-a", "sign-a"]);
  expect(kept.size).toBe(2);

  delete reply["sign-a"];
  await flush();
  // The same ids and keys again, so the API can tell that it is the same delivery.
  expect(sent.slice(2, 5)).toEqual(["photo-a", "sign-a", "key-a"]);
  expect(kept.size).toBe(0);
});

test("a refusal is reported and does not hold up the stops after it", async () => {
  const { sent, kept, flush } = phone([entry("a", 10), entry("b", 20)], {
    "key-a": refuse(409, "already_recorded"),
  });

  const refusals = await flush();

  expect(refusals).toEqual([
    {
      stopId: "a",
      orderNumber: "DM-a",
      problem: { status: 409, code: "already_recorded", title: "already_recorded" },
    },
  ]);
  expect(sent.at(-1)).toBe("key-b");
  expect(kept.size).toBe(0);
});
