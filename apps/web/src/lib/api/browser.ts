import createClient from "openapi-fetch";
import type { paths } from "@/lib/api/schema";
import { endSession, getAccessToken, refreshAccessToken } from "@/lib/api/session";

/** Paths anyone may call. Everything else is sent with the customer's access token. */
const PUBLIC = /^\/api\/v1\/(auth|zones|catalog|slots)\//;

async function authorisedFetch(request: Request): Promise<Response> {
  request.headers.set("Accept-Language", document.documentElement.lang);
  if (PUBLIC.test(new URL(request.url).pathname)) return fetch(request);

  const retry = request.clone();
  const send = (attempt: Request, token: string | null) => {
    if (token) attempt.headers.set("Authorization", `Bearer ${token}`);
    return fetch(attempt);
  };
  const response = await send(request, await getAccessToken());
  if (response.status !== 401) return response;

  const token = await refreshAccessToken();
  if (token) return send(retry, token);
  await endSession();
  return response;
}

export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "" : window.location.origin,
  fetch: authorisedFetch,
});
