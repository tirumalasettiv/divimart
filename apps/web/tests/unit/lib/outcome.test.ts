import { expect, test } from "vitest";
import type { RoundStop } from "@/lib/api/types";
import { emptyDraft, isDraftComplete, outcomeFields } from "@/lib/outcome";

const stop = { recipient_name: "Lakshmi", cod_due_paise: 32000 } as RoundStop;

test("a delivery carries the cash, how it was paid and what was not taken", () => {
  const draft = { ...emptyDraft(stop), amount: "318.50", rejected: { dal: 1, rice: 0 } };

  expect(outcomeFields({ ...draft, shortReason: " No change " })).toEqual({
    result: "delivered",
    rejected: [{ item_id: "dal", rejected_qty: 1 }],
    cod_collected_paise: 31850,
    cod_mode: "cash",
    cod_short_reason: "No change",
    signer_name: "Lakshmi",
  });
});

test("a failed delivery carries its reason and no money, whatever was typed before", () => {
  const draft = { ...emptyDraft(stop), result: "failed" as const, amount: "320", reason: "Away" };

  expect(outcomeFields(draft)).toEqual({
    result: "failed",
    failure_reason: "Away",
    rejected: [],
    cod_collected_paise: 0,
  });
});

test("it cannot be saved before the needed parts are filled in", () => {
  const draft = emptyDraft(stop);

  expect(isDraftComplete(draft, stop)).toBe(false);
  expect(isDraftComplete({ ...draft, amount: "0" }, stop)).toBe(true);
  expect(isDraftComplete({ ...draft, amount: "320", signer: " " }, stop)).toBe(false);
  expect(isDraftComplete(draft, { ...stop, cod_due_paise: 0 })).toBe(true);
  expect(isDraftComplete({ ...draft, result: "failed" }, stop)).toBe(false);
});
