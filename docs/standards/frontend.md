---
paths:
  - "apps/web/**"
---

# Frontend conventions (Next.js App Router, React, TypeScript strict, Tailwind)

Applies to `apps/web/**`. Adapted from Invora's `.claude/rules/frontend.md` and `apps/web/CLAUDE.md`.
DiviMart is a mobile-first installable PWA with three audiences (customer, admin, rider), so the
rules on PWA, offline, i18n and phone viewports are DiviMart additions.

## TypeScript

- `strict` is on and stays on. No `any`: use `unknown` and narrow, or the generated API type.
  No non-null `!` to silence the compiler where a real `undefined` is possible.
- **Types for API data come from the generated client** (`src/lib/api/`, built from the FastAPI
  OpenAPI schema). Never redeclare an API shape by hand. Never hand-edit generated files.
- `type` for unions and data shapes; discriminated unions for results
  (`type ActionResult = { ok: true } | { ok: false; error: string }`).
- Files are kebab-case (`cart-summary.tsx`), components PascalCase, hooks `useXxx`. Import app code
  through the `@/` alias. Full naming table: [naming.md](naming.md).

## Server and client components

- **Server Components by default.** Add `"use client"` only at the interactive leaf that needs
  state, effects or event handlers, and keep that leaf small. On a low-end Android phone over 3G,
  every kilobyte of client JavaScript costs the customer.
- **A `"use client"` module exports components only.** A constant or function exported from one
  reaches a Server Component as a client reference and breaks at runtime (an Invora production bug).
  Shared values go in plain modules (`lib/cod.ts`, `components/ui/button-class.ts`).
- Pass only serializable props across the boundary: no functions, class instances or `Date`s from
  a Server Component into a client one. Pass ISO strings and parse on the client.

## Data fetching

DiviMart has no BFF (decided 2026-12-19): the browser may call the FastAPI API directly through the
generated client, which the offline rider queue depends on. Server rendering is still the default
for reads.

- Reads happen in `page.tsx` (a Server Component) through the generated client wherever the page
  can render on the server. Client-side calls are for interactive flows that need them (cart
  updates, rider actions, offline queue replay) and also go through the generated client, never a
  hand-written `fetch` URL.
- **Parallel fetches are written** `Promise.all([getSlots(), getCategories()])`. The form
  `Promise.all([await a(), await b()])` *looks* parallel and is sequential (cost Invora 5–6 s on one
  screen).
- Role gates on pages (`admin`, `rider`) redirect early, **outside** any try/catch: `redirect()`
  works by throwing. The page gate is UX; the API is the boundary.
- A failed fetch renders an explicit error state (`<LoadError>`), never placeholder prices, stock
  or totals (project rule: no invented data).
- Pages that read per-user data (cart, orders, manifest) are dynamic
  (`export const dynamic = "force-dynamic"` or `cookies()`/`headers()` usage). Catalog pages may be
  cached with explicit revalidation.

## Auth tokens in the browser

- The refresh token lives only in the `HttpOnly; Secure; SameSite=Strict` cookie set by the API.
  The access token is kept in memory, **never** in `localStorage`, `sessionStorage` or IndexedDB.
- Never log, render or send a token, OTP or password to analytics or error reporting.

## Mutations

- Server actions live in an `actions.ts` beside the route group, start with `"use server"`, are
  named `xxxAction`, return `Promise<ActionResult>`, and call `revalidatePath`/`revalidateTag` on
  success.
- **Show the API's error message** (the problem+json `title`, already localized by
  `Accept-Language`) verbatim. Never invent client-side error text for a server rule (slot closed,
  out of stock, COD not allowed).
- **A permission that decides a control comes from the server**, e.g. `canPayCod` computed by the
  API from the cart's `cod_eligible` lines and the customer's COD-defaulter flag. Never recompute
  COD eligibility in the browser.
- Money and stock mutations send an `Idempotency-Key` header (UUID v4), generated once per user
  intent, so a double tap or a retried request never places two orders.

## Money, dates and language

- **Money is formatted by `lib/format.ts` only** (`formatPaise(45000) → "₹450.00"`,
  `formatPaiseTrim → "₹450"`). Never format with ad-hoc arithmetic like `amount / 100` in a
  component, and never use floats for sums. Use `Intl.NumberFormat("en-IN")` grouping (₹1,00,000)
  inside that one helper.
- **Dates and times display in Asia/Kolkata**, formatted by `lib/format.ts`, regardless of the
  device's time zone. The API sends UTC.
- All user-facing strings come from `messages/{en,te}.json` (next-intl). No hard-coded copy in
  components, even while only English ships. Keys are `area.screen.element`.
- Labels are sentence case, never Title Case.

## PWA and offline (DiviMart)

- Design for 360 px wide first; check 320 px. Touch targets at least 44×44 px.
- The rider view must work offline: actions go into the IndexedDB queue (`lib/offline/`) with their
  idempotency key and `client_recorded_at`, and replay in order when back online.
- The service worker never caches pages or API responses. P2-RID-01 needs the rider's stop list to
  open offline; how to store it is decided there, and it must be cleared on sign-out.

## Accessibility

- Semantic elements first (`button` for actions, `a`/`Link` for navigation), every input labelled,
  focus visible, keyboard reachable, dialogs trap and restore focus.
- Target WCAG 2.1 AA. Telugu text needs a font with full Telugu glyph coverage and enough line
  height for stacked vowel signs; check it renders before shipping the toggle.

## Styling

- Tailwind utilities with design tokens (CSS variables), never a resolved hex value in a component.
- `cn()` (`lib/cn.ts`) merges class names; no string concatenation of conditional classes.
- Set the spacing scale and root line-height once in the Tailwind config/CSS and don't override them
  per component (two of Invora's shipped visual bugs came from per-component overrides).

## Build hygiene

- Before calling a change done: `pnpm --filter web typecheck && pnpm --filter web lint &&
  pnpm --filter web build`, plus unit tests.
- Never delete `.next` or build into it while a dev server is running.
- A UI change is done when it looks right in the running app at a phone viewport, not when it
  compiles.
