# DiviMart coding standards

These standards are adapted from the Invora repository's conventions (its root and per-app
`CLAUDE.md`, `.claude/rules/*.md`, `.claude/skills/*`, `pyproject.toml`, ESLint/tsconfig,
`.editorconfig`, pre-commit and CI configs, and patterns visible in its code). Invora is a
Next.js + FastAPI + PostgreSQL app, so most rules carry over directly. Where Invora's stack,
product or quirks differ from DiviMart, the rule was changed or dropped and the change is listed in
[invora-differences.md](invora-differences.md).

DiviMart's project instructions and `docs/architecture.md` win over anything here. Where this
folder and the architecture doc disagree, fix one of them in the same PR.

| File | Covers |
|---|---|
| [naming.md](naming.md) | one table of every naming rule across frontend, backend and database |
| [frontend.md](frontend.md) | Next.js App Router, TypeScript, components, data fetching, PWA, i18n, a11y |
| [backend-python.md](backend-python.md) | Python style, typing, async, module layering, errors, logging, security |
| [api-design.md](api-design.md) | REST conventions, status codes, problem+json errors, schemas, pagination, contract pipeline |
| [database.md](database.md) | PostgreSQL modelling, SQLAlchemy queries, transactions, Alembic migrations |
| [testing.md](testing.md) | test layout, naming, determinism, e2e on a mobile viewport |
| [tooling.md](tooling.md) | reference configs (ruff, mypy, tsconfig, ESLint, Prettier, pre-commit, CI) to adopt when scaffolding |
| [invora-differences.md](invora-differences.md) | what was changed or dropped from Invora, and why |

The first six load into Claude Code automatically, through links in `.claude/rules/`, when it works on
the files listed under `paths` at the top of each. See [claude-files.md](../claude-files.md).

## Non-negotiables (hold everywhere, even without opening a file)

1. **Money is integer paise (`bigint`), never float, never `numeric`, never a formatted string.**
   Columns and JSON fields end in `_paise`. Currency is always INR, so there is no currency column.
2. **Timestamps are stored in UTC** (`timestamptz`, `datetime.now(UTC)`), fields end in `_at`.
   Asia/Kolkata (IST) is used only for display and for the weekly schedule (cutoff Friday 17:00 IST).
3. **Authorization is server-side on every endpoint**, as a dependency, against the caller's role
   (customer, admin, delivery). Hiding a control in the UI is UX, not security.
4. **Admin and money actions write an audit row in the same transaction as the change.** The audit
   log is append-only.
5. **COD eligibility comes from data, never code.** Use the `cod_eligible` category/product flag
   and the customer's COD-defaulter flag; never hard-code "rice" or "pulses".
6. **Secrets come from environment variables only.** No keys, tokens or `.env` files in the repo.
7. **Mobile numbers and addresses are personal data (DPDP Act 2023).** Never log OTPs, passwords,
   tokens, full mobile numbers or full addresses.
8. **No invented data.** An unbuilt or failed screen shows an explicit empty or error state, never
   plausible sample prices, stock or totals.
9. **Ask before destructive actions**: dropping tables or columns, force-push, anything against
   production.
10. **Done means verified.** Run the relevant checks and read their output; a UI change is done
    when it looks right in the running app on a phone-sized viewport, not when it compiles.
