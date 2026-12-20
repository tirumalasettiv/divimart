// @vitest-environment node
import { NextRequest } from "next/server";
import { expect, test } from "vitest";
import proxy from "@/proxy";

function visit(path: string, role: string | null): string | null {
  const headers = role ? { Cookie: `divimart_signed_in=${role}` } : undefined;
  const response = proxy(new NextRequest(`http://localhost:3000${path}`, { headers }));
  const location = response.headers.get("location");
  return location && new URL(location).pathname;
}

test.each([
  ["/", null, "/login"],
  ["/checkout", null, "/login"],
  ["/admin", null, "/login"],
  ["/te/cart", null, "/te/login"],
  ["/login", null, null],
  ["/~offline", null, null],
  ["/login", "customer", "/"],
  ["/te/login", "customer", "/te"],
  ["/cart", "customer", null],
  // Cookies from before they held a role.
  ["/cart", "1", null],
  ["/admin", "1", "/"],
  // TC-ADM-02: admin pages are not rendered for anyone else.
  ["/admin", "customer", "/"],
  ["/te/admin/orders", "customer", "/te"],
  ["/admin", "delivery", "/rider"],
  ["/", "delivery", "/rider"],
  ["/login", "delivery", "/rider"],
  ["/te/cart", "delivery", "/te/rider"],
  ["/rider", "delivery", null],
  ["/rider", "customer", "/"],
  ["/rider", "admin", "/admin"],
  ["/rider", null, "/login"],
  ["/~rider", null, null],
  ["/policies/privacy", null, null],
  ["/te/policies/terms", "admin", null],
  ["/te/~rider", "delivery", null],
  ["/administrator", "customer", null],
  ["/admin", "admin", null],
  ["/te/admin", "admin", null],
  ["/login", "admin", "/admin"],
  ["/", "admin", "/admin"],
  ["/te/cart", "admin", "/te/admin"],
  ["/~offline", "admin", null],
])("%s, signed in as %s, goes to %s", (path, role, target) => {
  expect(visit(path, role)).toBe(target);
});
