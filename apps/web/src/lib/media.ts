import { sendPicture } from "@/lib/api/pictures";

const WIDTHS = [320, 640, 1080] as const;

/** The API made each photo in these widths; the phone picks the one it needs. */
export function photoSources(imageId: string) {
  const url = (width: number) => `/media/products/${imageId}-${width}.webp`;
  return { src: url(640), srcSet: WIDTHS.map((width) => `${url(width)} ${width}w`).join(", ") };
}

/** Sends a picture under an id chosen here, so sending it again does not store it twice. */
export async function uploadPicture(
  kind: "product" | "complaint_photo" | "manifest_photo",
  file: Blob,
) {
  const id = crypto.randomUUID();
  const sent = await sendPicture(id, kind, file);
  return sent.ok ? { ok: true as const, data: id } : sent;
}
