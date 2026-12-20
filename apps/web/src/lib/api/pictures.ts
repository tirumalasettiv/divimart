import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { paths } from "@/lib/api/schema";

type Kind = paths["/api/v1/media/uploads/{asset_id}"]["put"]["parameters"]["query"]["kind"];

export const sendPicture = (id: string, kind: Kind, file: Blob) =>
  settle(
    api.PUT("/api/v1/media/uploads/{asset_id}", {
      params: { path: { asset_id: id }, query: { kind } },
      // The contract describes the body as text; what travels is the picture itself.
      body: file as unknown as string,
      bodySerializer: (body) => body as unknown as Blob,
      headers: { "Content-Type": file.type },
    }),
  );
