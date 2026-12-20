import { describe, expect, test } from "vitest";
import { NetworkOnly } from "serwist";
import { offlinePageFor } from "@/sw/offline-url";
import { runtimeCaching } from "@/sw/runtime-caching";

function ruleFor(path: string, init: { mode?: RequestMode; rsc?: boolean } = {}) {
  const url = new URL(path, "https://divimart.test");
  const request = {
    url: url.href,
    mode: init.mode ?? "cors",
    headers: new Headers(init.rsc ? { RSC: "1" } : {}),
  } as Request;
  return runtimeCaching.find(
    ({ matcher }) =>
      typeof matcher === "function" &&
      matcher({ url, request, sameOrigin: true, event: {} as ExtendableEvent }),
  );
}

test.each([
  ["/rider", "/~rider"],
  ["/te/rider", "/te/~rider"],
  ["/orders", "/~offline"],
  ["/te/orders", "/~offline"],
  ["/riders", "/~offline"],
])("without signal, %s opens %s", (path, shell) => {
  expect(offlinePageFor(path)).toBe(shell);
});

describe("service worker caching", () => {
  test.each([
    ["an API response", "/api/v1/orders", {}],
    ["a full page", "/orders", { mode: "navigate" as const }],
    ["an in-app navigation", "/orders?_rsc=1", { rsc: true }],
  ])("never stores %s, which may hold personal data", (_name, path, init) => {
    const handler = ruleFor(path, init)?.handler;

    expect(handler === undefined || handler instanceof NetworkOnly).toBe(true);
  });

  test("page loads have a rule, so the offline page can replace a failed one", () => {
    expect(ruleFor("/orders", { mode: "navigate" })?.handler).toBeInstanceOf(NetworkOnly);
  });
});
