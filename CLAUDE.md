# DiviMart

Online grocery staples with weekly Sunday delivery. Read `docs/architecture.md` for design,
`docs/implementation-plan.md` for tasks and `docs/standards/` before writing code in that area.
Product rules are in `MEMORY.md`; current state and next steps are in `scratchpad.md`.

## Rules for every change

- Money is integer paise (`*_paise`, `bigint`, non-negative checks). Timestamps are UTC
  `timestamptz` (`*_at`). The weekly schedule is computed in Asia/Kolkata.
- The server is the only authority on price, stock, COD eligibility and payment status. Amounts sent
  by the client are ignored.
- Every route declares its roles with `require_roles(...)`.
- Money and stock writes need an `Idempotency-Key`. Webhooks are verified on the raw body before
  parsing.
- Never log mobile numbers, addresses, OTPs, passwords or tokens. The redaction tests in
  `apps/api/tests/test_logging.py` must stay green.
- Secrets come from environment variables only: none in code, fixtures, Terraform outputs or tests.
- Migrations are expand-then-contract. No table or column drop, force-push or production change
  without the owner's explicit approval.
- Modules call each other only through `service.py`, never each other's tables.
- UI text goes through `apps/web/messages/en.json` keys, never hard-coded.
- The service worker never caches pages or API responses (`apps/web/src/sw/runtime-caching.ts`).

## Commands

| | API (`apps/api`) | Web (repo root) |
| --- | --- | --- |
| Install | `uv sync` | `pnpm install` |
| Run | `uv run uvicorn divimart.main:create_app --factory --reload` | `pnpm dev` |
| Test | `uv run pytest` | `pnpm test` |
| Check | `uv run ruff check && uv run ruff format --check && uv run mypy` | `pnpm lint && pnpm format:check && pnpm typecheck && pnpm build` |

The API reads `.env` at the repo root; copy `.env.example` and set `APP_ENV=dev`.
