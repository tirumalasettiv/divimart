import createMiddleware from "next-intl/middleware";
import { type NextRequest, NextResponse } from "next/server";
import { routing } from "@/i18n/routing";

const localise = createMiddleware(routing);
const LOCALE_PREFIX = /^\/(?:en|te)(?=\/|$)/;
const STAFF_PATH = /^\/(?:admin|rider)(?=\/|$)/;
/** Where each role works. Everyone else, customers included, has the shop. */
const STAFF_HOME = new Map([
  ["admin", "/admin"],
  ["delivery", "/rider"],
]);
/** Shells without anybody's data, which the service worker keeps for when there is no signal. */
const SHELLS = new Set(["/~offline", "/~rider"]);

/**
 * Chooses the first screen. The cookie only names the role that signed in on this browser: the API
 * still checks every request, so forging it shows a screen with nothing in it.
 */
export default function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const prefix = LOCALE_PREFIX.exec(pathname)?.[0] ?? "";
  const path = pathname.slice(prefix.length) || "/";
  const role = request.cookies.get("divimart_signed_in")?.value;

  if (SHELLS.has(path) || path.startsWith("/policies/")) return localise(request);
  if (!role) return path === "/login" ? localise(request) : redirect(request, `${prefix}/login`);
  const home = STAFF_HOME.get(role);
  const isRightScreen = home
    ? path === home || path.startsWith(`${home}/`)
    : path !== "/login" && !STAFF_PATH.test(path);
  if (!isRightScreen) return redirect(request, home ? prefix + home : prefix || "/");
  return localise(request);
}

function redirect(request: NextRequest, pathname: string) {
  const url = request.nextUrl.clone();
  url.pathname = pathname;
  url.search = "";
  return NextResponse.redirect(url);
}

export const config = {
  // Everything except the API, the service worker, Next internals and files with an extension.
  matcher: "/((?!api|serwist|_next|.*\\..*).*)",
};
