import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import { setAccessToken } from "@/lib/api/session";

const server = vi.fn<(request: Request | string) => Promise<Response>>();
const json = (body: unknown, status = 200) => Promise.resolve(Response.json(body, { status }));
const pathOf = (request: Request | string) =>
  new URL(typeof request === "string" ? request : request.url, "http://localhost").pathname;
const refreshes = () =>
  server.mock.calls.filter(([request]) => pathOf(request) === "/api/v1/auth/refresh").length;

beforeEach(() => {
  setAccessToken(null);
  vi.stubGlobal("fetch", server);
});
afterEach(() => {
  server.mockReset();
  vi.unstubAllGlobals();
});

/** Accepts only the newest token, as the API does after a restart or 15 minutes. */
function acceptOnly(token: string) {
  server.mockImplementation((request) => {
    if (pathOf(request) === "/api/v1/auth/refresh") return json({ access_token: token });
    const sent = (request as Request).headers.get("Authorization");
    return sent === `Bearer ${token}`
      ? json({ lines: [] })
      : json({ code: "not_signed_in", title: "Please log in to continue.", status: 401 }, 401);
  });
}

test("an expired access token is renewed and the request repeated", async () => {
  setAccessToken("old");
  acceptOnly("new");

  const result = await settle(api.GET("/api/v1/cart"));

  expect(result.ok).toBe(true);
  expect(refreshes()).toBe(1);
});

test("a repeated request still carries its body", async () => {
  setAccessToken("old");
  acceptOnly("new");

  await settle(api.PUT("/api/v1/cart", { body: { items: [] } }));

  const [last] = server.mock.lastCall ?? [];
  expect(await (last as Request).json()).toEqual({ items: [] });
});

test("several requests at once share one renewal", async () => {
  acceptOnly("new");

  await Promise.all([1, 2, 3].map(() => settle(api.GET("/api/v1/cart"))));

  expect(refreshes()).toBe(1);
});

test("no connection is reported as that, and does not sign anyone out", async () => {
  server.mockRejectedValue(new TypeError("Failed to fetch"));

  const result = await settle(api.GET("/api/v1/cart"));

  expect(result).toMatchObject({ ok: false, problem: { code: "unreachable" } });
  expect(server.mock.calls.map(([request]) => pathOf(request))).not.toContain(
    "/api/v1/auth/logout",
  );
});
