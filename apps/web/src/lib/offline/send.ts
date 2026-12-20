import { api } from "@/lib/api/browser";
import { sendPicture } from "@/lib/api/pictures";
import { settle } from "@/lib/api/result";
import type { Sender } from "@/lib/offline/outbox";

export const sender: Sender = {
  picture: ({ id, kind, file }) => sendPicture(id, kind, file),
  outcome: ({ stopId, key, outcome }) =>
    settle(
      api.POST("/api/v1/rider/stops/{stop_id}/outcome", {
        params: { path: { stop_id: stopId }, header: { "Idempotency-Key": key } },
        body: outcome,
      }),
    ),
};
