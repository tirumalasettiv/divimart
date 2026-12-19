# What changed from Invora, and why

Source: the Invora repository at commit `7802cf7` (read-only). Files read: root `CLAUDE.md`,
`apps/api/CLAUDE.md`, `apps/web/CLAUDE.md`, `.claude/rules/{frontend,backend-python,api-design,database,design-system,testing}.md`,
`.claude/skills/{api-endpoint,db-migration}/SKILL.md`, `docs/claude-instructions.md`,
`apps/api/pyproject.toml`, `apps/web/{tsconfig.json,eslint.config.mjs}`, `.editorconfig`,
`.pre-commit-config.yaml`, `.github/workflows/ci.yml`, and code in `db/base.py`, `db/types.py`,
`domain/enums.py`, `domain/money.py` and a sample migration.

## Checked against DiviMart's project rules: no conflict

| DiviMart rule | Invora | Result |
|---|---|---|
| Money as integer paise | Integer minor units (`BIGINT`) plus a currency column, never float | Same principle. DiviMart is INR-only, so the currency column is dropped and fields are named `_paise` instead of `_minor`. Invora's cross-currency rules (FX conversion before `SUM`/sort) don't apply. |
| Timestamps in UTC | `timestamptz` everywhere, `datetime.now(UTC)`, no naive datetimes | Same. DiviMart adds IST only for display and the weekly cutoff. |
| Secrets in env vars only | One root `.env` from `.env.example`, real env vars when deployed | Same, kept. |
| Roles enforced server-side | Authorization as a FastAPI dependency; UI gating is UX | Same, kept. |
| Admin and money actions audited | `audit_event` append-only via trigger, written in the same transaction | Same, kept (as `audit_log`, the architecture's name). |
| Ask before destructive actions | Never deploy or reset DB without being asked | Same, kept. |

## Stack differences: rule changed for DiviMart

| Area | Invora | DiviMart (from architecture/project instructions) | What the standards say |
|---|---|---|---|
| Browser ↔ API | **BFF only**: the browser never calls Python; Next.js Server Components and server actions call FastAPI over a private network; no CORS | Browser holds a Bearer access token, refresh token in a cookie scoped to `/api/v1/auth`; rider view queues actions offline in IndexedDB and replays them | Server-rendered reads by default, but client calls through the generated client are allowed. **Open decision, see below.** |
| Backend layout | Layered by kind: `routers/`, `services/`, `domain/`, `integrations/` | Layered by module: `modules/<name>/{router,schemas,models,service,repository,tasks}.py` | Invora's "who owns what" rules kept, mapped onto per-module files. Cross-module access only via `service.py`. |
| API versioning | None (internal API; generated SDK catches breaks) | `/api/v1` | Versioned. |
| Error shape | FastAPI `{"detail": "<sentence>"}` | RFC 9457 problem+json with stable `code`, localized `title` | problem+json. Invora's "full sentence, shown verbatim" rule kept for `title`. |
| Primary keys | UUID v4 via `gen_random_uuid()` | UUID v7 (time-ordered) | UUID v7. |
| Background jobs | Custom `outbox` table drained by its own worker with `SKIP LOCKED` | Procrastinate (Postgres-backed queue) | Procrastinate. The "enqueue in the same transaction, never commit inside" rule is kept. |
| TS client generator | `@hey-api/openapi-ts` into `packages/api-client` | `openapi-typescript` + `openapi-fetch` into `apps/web/src/lib/api/` | DiviMart's. Rules (never hand-edit, operationId = handler name, CI staleness check) kept. |
| Test location | Everything under root `tests/{api,unit,e2e}`, never beside source | Module unit tests in `modules/<name>/tests/`, integration tests in `apps/api/tests/` with testcontainers | DiviMart's. |
| Type checking | `mypy` non-strict (`check_untyped_defs`) | `mypy --strict` | Strict. |
| Formatter (web) | ESLint only | ESLint + Prettier | Both. |
| Auth | Microsoft Entra; web app is the OAuth client; encrypted session cookies | Own auth: mobile number + password (Argon2id), SMS OTP, short-lived JWT + rotating refresh | Invora's sign-in rules dropped entirely. Kept only the "dev bypass refused in prod" guard. |
| Cloud | Azure Container Apps, Azure Postgres, Blob | AWS ap-south-1, RDS, S3 | Azure specifics dropped. |
| Runtimes | Python 3.13, Node 24 | Architecture says Python 3.12, Node 22 | Configs in `tooling.md` assume 3.13 / Node 24. **Open decision, see below.** |

## Invora-specific rules dropped

- **"Every migration safe to run twice" (`IF NOT EXISTS` on everything).** Invora needs this only
  because its migration `0001` builds the schema from the *current* models, so later revisions can
  meet columns that already exist. DiviMart should not copy that design; its migrations run in
  order from an empty database. Kept: one statement per `op.execute()` (an asyncpg limit), never
  edit an applied migration, never route the DB URL through `configparser`.
- **Prisma read-only lens** (`prisma/`, `scripts/prisma.sh`). Not in DiviMart's stack.
- **"Azure Postgres is the only database; there is no dev database."** DiviMart uses a local Docker
  Postgres for development and a throwaway one for tests. That is safer; don't import Invora's setup.
- **Design-system fidelity rules** (DM Sans with the `opsz` axis, a 20 px browser root font,
  vendored `packages/ds`, `qrow` grid tables, `PendingScope`). Tied to Invora's design. Kept the
  general lessons: one spacing scale, one root line-height, tokens not hex values, verify visually.
- **Invora product rules**: SAP-only ERP, supplier master sync, approval signature tiers by USD
  value, no persona impersonation via the role switcher, multi-currency FX.
- **"Where the design fails WCAG AA, match the design and note the exception."** Not carried over:
  DiviMart has no fixed external design to match, so the target is plain WCAG 2.1 AA.
- **`SCRATCHPAD.md` status file and the per-path `.claude/rules` layout.** These are how Invora
  organizes instructions for Claude Code, not coding standards. `tooling.md` suggests mirroring the
  `settings.json` deny/ask idea once DiviMart has a `CLAUDE.md`.

## Open decisions for the owner

1. **BFF or direct API calls from the browser.** Invora's BFF keeps tokens out of the browser and
   needs no CORS; DiviMart's architecture already assumes direct calls (Bearer token, refresh cookie
   on `/api/v1/auth`, offline rider queue). Recommendation: keep the architecture's direct model,
   because the offline rider queue needs to replay to the API from the device, and keep the access
   token in memory only. If you'd rather have the BFF, the architecture's auth section changes.
2. **Runtime versions.** Node 22 leaves active LTS support and reaches end of life in April 2027,
   close to DiviMart's launch; Node 24 is the current LTS. Recommendation: Python 3.13 and Node 24,
   as Invora uses, and update the architecture doc's tooling line to match.

## Inconsistencies noticed in DiviMart's own docs (not from Invora)

- `docs/architecture.md` says `messages/{te,en}.json` with "te is default"; the owner's later
  decision (2026-12-13) is English first with a Telugu toggle hidden until ready.
- The architecture's admin module still mentions a "COD cap" setting; the project instructions say
  there is no COD amount limit.
- The architecture's schema names some actor columns without `_id` (`collected_by`,
  `requested_by`). `naming.md` asks for `collected_by_id`; pick one before the first migration.
