---
paths:
  - "apps/api/**/*.py"
  - "apps/api/pyproject.toml"
---

# Python backend conventions (FastAPI, async SQLAlchemy 2, Pydantic v2)

Applies to `apps/api/**`. Adapted from Invora's `.claude/rules/backend-python.md` and
`apps/api/CLAUDE.md`. The main structural change: Invora layers code by kind (`routers/`,
`services/`, `domain/`), DiviMart's architecture layers it **by module** (`modules/<name>/…`), so
the layering table below is per module.

## Style and typing

- PEP 8, enforced by **ruff** (line length 100). Run `uv run ruff check --fix` and
  `uv run ruff format` before calling a change done; never hand-format against the formatter.
  Config: [tooling.md](tooling.md).
- Every function signature is fully typed, including the return type. Modern syntax: `list[str]`,
  `X | None`, PEP 695 generics (`class Page[T]`).
- **`mypy --strict` must stay clean** (Invora runs non-strict mypy; DiviMart's architecture asks
  for strict). Prefer a correct type or a `Protocol` over `cast()`; prefer `cast()` over
  `# type: ignore`, and every ignore names its code (`# type: ignore[arg-type]`).
- Names: `snake_case` functions and modules, `PascalCase` classes, `UPPER_SNAKE` constants, leading
  `_` for module-private. Full table: [naming.md](naming.md).
- Docstrings say *why*, not what. A module docstring states the invariant the module owns (for
  example `core/money.py`: "money is integer paise; never float").

## Async

- Async end to end. No blocking I/O inside `async def`: no `requests`, no `time.sleep`, no sync file
  I/O on a request path. Use `httpx.AsyncClient`, async SDK clients, or `asyncio.to_thread` for an
  unavoidable sync call (e.g. Argon2 hashing). Ruff's `ASYNC` rules flag most of these.
- Never share an `AsyncSession` across concurrent tasks: one request, one session (`SessionDep`).

## Module layout and layering

Each module under `src/divimart/modules/<name>/` follows the same shape:

| File | Owns | Never |
|---|---|---|
| `router.py` | HTTP: params, role dependency, response model, **the commit** | business rules, raw SQL |
| `schemas.py` | Pydantic request/response models | ORM imports |
| `models.py` | SQLAlchemy models for the tables this module owns | business logic |
| `service.py` | orchestration that touches the session; the module's public API for other modules | `commit()` (the router owns the transaction) |
| `repository.py` | queries for this module's tables | another module's tables |
| `domain.py` | pure rules: state machines, pricing, COD eligibility, cutoff maths | SQLAlchemy, a session, or any I/O |
| `tasks.py` | Procrastinate tasks for this module | being the only place a rule is enforced |

- **Modules talk to each other only through `service.py` functions**, never through another
  module's models, repository or tables (architecture rule).
- External systems (Razorpay, MSG91, S3) live in `integrations/` behind a `Protocol`, with a real
  client and a local fake selected by config. SDK types never leak past the protocol.
- `GET /api/v1/healthz` says the process is alive; `GET /api/v1/readyz` checks Postgres and Valkey.
- Shared plumbing (config, db session, security, errors, logging, money, time, i18n) lives in
  `core/`.

## Dependency injection

- Use `Annotated` aliases from `core/deps.py`: `SessionDep`, `SettingsDep`, `CurrentUser`,
  `ActorDep`. Don't call `get_settings()` inside a handler when `SettingsDep` will do.
- **Never `@lru_cache` a function that takes `Settings`**: Pydantic v2 models are unhashable and it
  fails on the first request, not at import. Process singletons take no argument and read
  `get_settings()`.

## Domain invariants

- **Money is integer paise.** `core/money.py` owns conversion (`rupees_to_paise`, done with
  `Decimal` and `ROUND_HALF_UP`) and formatting for SMS. Never `float` money anywhere, including in
  intermediate maths; percentages (the 10% delivery fee) are computed in integer paise with one
  documented rounding rule.
- **Time is UTC.** `datetime.now(UTC)`, never naive datetimes. `core/time.py` converts to
  Asia/Kolkata only for the weekly schedule and for display text such as SMS.
- **Order, payment and delivery status changes go through the module's state machine** in
  `domain.py`. Never assign `order.status` directly. Illegal transition → `InvalidTransition` → 409.
- **COD eligibility is computed in one place** (`orders/domain.py` or `payments/domain.py`) from the
  `cod_eligible` flag on the product/category and the customer's COD-defaulter flag. Never test
  product names or category slugs in code.
- **Audit and job enqueue never commit.** `audit.record()` and task deferral inside a request use
  the request's transaction, so the change, its audit row and its job land together or not at all.

## Errors

- Domain code raises domain exceptions (`InvalidTransition`, `SlotClosed`, `OutOfStock`,
  `CodNotAllowed`, `InsufficientRole`); a central handler in `main.py` maps them to RFC 9457
  problem+json with a stable `code` and a localized `title` (see [api-design.md](api-design.md)).
  Chain with `raise … from exc`.
- Catch the narrowest exception actually raised. No bare `except:`; no `except Exception` outside a
  top-level worker loop, and that one logs.

## Logging, secrets and personal data

- `structlog` only, never `print`. Event names are dotted and stable:
  `log.warning("divimart.payments.signature_invalid", order_id=str(order.id))`.
- **Never log** OTPs, passwords, tokens, Razorpay secrets or signatures, the database URL, full
  mobile numbers (mask to the last 4 digits) or addresses. Audit payloads go through
  `audit.record()`, which redacts these fields.
- Settings come from environment variables via `pydantic-settings` (`core/config.py`). One `.env`
  for local development, at the repo root, gitignored; `.env.example` lists every variable with no
  real values.

## Pydantic v2

- Request/response models live in the module's `schemas.py`; ORM-backed outputs subclass a shared
  `ORMModel` (`from_attributes=True`).
- A field that is optional in TypeScript almost always means a missing default here: fix the
  contract in the model, not in React.
- Validate at the edge with `Field(...)` constraints and `Annotated` types (`MobileNumber`,
  `Pincode`, `Paise = Annotated[int, Field(ge=0)]`), not with ad-hoc `if` checks in a handler.

## Security baseline

- Authorization is a dependency (`Depends(require_roles(Role.ADMIN))`), never an `if role == …`
  inside a handler. A route without a role dependency fails a CI test.
- No SQL built by string formatting from request data: SQLAlchemy expressions or bound parameters.
- Passwords: Argon2id. OTPs: hashed at rest, short expiry, attempt limits, resend cooldown,
  per-number and per-IP rate limits. Razorpay: verify signatures server-side; never trust a
  client-reported payment status.
- Any dev-only auth bypass must be refused outright when `APP_ENV=prod`; never widen that guard.
