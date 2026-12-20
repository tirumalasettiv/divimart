"use client";

import { useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { OutcomeFields } from "@/components/rider/outcome-fields";
import { outlinePill } from "@/components/ui/button-class";
import { CheckField } from "@/components/ui/check-field";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { RoundStop } from "@/lib/api/types";
import { emptyDraft, isDraftComplete, outcomeFields } from "@/lib/outcome";
import { useAction } from "@/lib/use-action";
import { useIntentKey } from "@/lib/use-intent-key";

/** For when a rider's phone failed and the printed, signed sheet came back instead. */
export function PaperOutcome({
  stop,
  onClose,
  onSaved,
}: {
  stop: RoundStop;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = useTranslations("admin.paper");
  const tStop = useTranslations("rider.stop");
  const { run, problem, isBusy } = useAction();
  const intentKey = useIntentKey();
  const [draft, setDraft] = useState(() => emptyDraft(stop));
  const [isSigned, setIsSigned] = useState(false);
  const [recordedAt] = useState(() => new Date().toISOString());

  async function save(event: FormEvent) {
    event.preventDefault();
    const body = {
      ...outcomeFields(draft),
      has_paper_signature: isSigned,
      recorded_at: recordedAt,
    };
    await run(
      () =>
        settle(
          api.POST("/api/v1/admin/stops/{stop_id}/outcome", {
            params: {
              path: { stop_id: stop.id },
              header: { "Idempotency-Key": intentKey(body) },
            },
            body,
          }),
        ),
      onSaved,
    );
  }

  return (
    <Sheet title={t("title")} subtitle={stop.recipient_name} onClose={onClose}>
      <form onSubmit={save} className="flex scroll-quiet flex-col gap-4">
        <OutcomeFields stop={stop} draft={draft} onChange={setDraft} />
        {draft.result === "delivered" && (
          <CheckField
            label={t("signed")}
            checked={isSigned}
            onChange={(event) => setIsSigned(event.target.checked)}
          />
        )}
        <Notice problem={problem} />
        <button
          type="submit"
          disabled={isBusy || !isDraftComplete(draft, stop)}
          className={outlinePill()}
        >
          {tStop("save")}
        </button>
      </form>
    </Sheet>
  );
}
