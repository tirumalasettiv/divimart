# Web app

Next.js App Router PWA. Conventions: `docs/standards/frontend.md` and `docs/standards/testing.md`.

## Commands (run at the repo root)

|              |                                                                  |
| ------------ | ---------------------------------------------------------------- |
| Install      | `pnpm install`                                                   |
| Run on :3000 | `pnpm dev`                                                       |
| Test         | `pnpm test`                                                      |
| One file     | `pnpm --filter web test tests/unit/manifest.test.ts`             |
| One test     | `pnpm --filter web test -t "<title>"`                            |
| Check        | `pnpm lint && pnpm format:check && pnpm typecheck && pnpm build` |

## Structure

- One app serves all three audiences as route groups under `src/app/[locale]`. English is the only
  locale and has no URL prefix.
- The browser calls the API directly at `/api/v1`, with no Next.js proxy, because the offline rider
  queue must replay from the device (ADR 0001). Server components call the API only to render public
  pages.
- The generated API client in `src/lib/api/` comes with P0-DEV-04.

## Rules

- Every page and layout calls `pageLocale(params)` first (`src/i18n/page-locale.ts`).
- `src/sw/runtime-caching.ts` keeps pages and API responses out of the service worker cache; its test
  must stay green.
- ESLint stays on 9 and TypeScript on 6.0 until `eslint-config-next` supports newer versions.
