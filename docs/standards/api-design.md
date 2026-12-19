---
paths:
  - "apps/api/src/divimart/**/{router,schemas}.py"
  - "apps/api/src/divimart/main.py"
  - "apps/api/src/divimart/core/{deps,errors,health}.py"
  - "apps/web/src/lib/api/**"
  - "packages/api-contract/**"
---

# API design and the contract

Applies to every `router.py`, `schemas.py`, `main.py`, `core/deps.py` and the web app's generated
client. Adapted from Invora's `.claude/rules/api-design.md`. Two deliberate changes: DiviMart's API
is versioned under `/api/v1` and returns RFC 9457 problem+json errors, both per
`docs/architecture.md`.

## Contract pipeline

`FastAPI handlers → app.openapi() → packages/api-contract/openapi.json → openapi-typescript → apps/web/src/lib/api/`

- **Regenerate the client after any Pydantic or route change**, then run the web typecheck. A
  contract break must surface as a `tsc` error; that is the point of the pipeline.
- Generated files are never hand-edited. CI regenerates and fails if the committed output differs.
- **The OpenAPI `operationId` is the Python handler name** (set a `generate_unique_id_function`
  that returns `route.name`). Renaming `async def list_products` is a breaking change.
- Fix a contract mismatch in Python (the schema), not with a cast in React.

## Resources and verbs

- Base path `/api/v1`. Plural nouns, kebab-case paths, ids in the path:
  `/api/v1/orders/{order_id}/items`.
- `GET` reads and never writes. `POST` creates or performs an action. `PUT` replaces, `PATCH`
  partially updates, `DELETE` removes.
- **A state transition is an action sub-resource**, not a `PATCH status`:
  `POST /orders/{order_id}/cancel`, `POST /rider/stops/{stop_id}/outcome`,
  `POST /admin/slots/{slot_id}/close`. The state machine decides legality. The COD-defaulter flag is
  not a state: an admin sets or clears it, with a reason, through
  `PATCH /admin/customers/{customer_id}`.
- Handlers are `async def verb_noun` (`list_products`, `place_order`, `mark_stop_failed`).
- An endpoint a screen reads for another role's context gets its own narrowly scoped route, not a
  wider grant (the rider manifest shows the COD-defaulter flag through the manifest route, not by
  granting riders the admin customer endpoint).

## Status codes

| Code | When |
|---|---|
| 200 / 201 / 204 | read or update / created / no body |
| 400 | malformed request the schema could not catch |
| 401 | no or invalid access token |
| 403 | authenticated but wrong role (`InsufficientRole`) |
| 404 | resource does not exist, or is not visible to this caller (a customer asking for another customer's order) |
| 409 | illegal state transition (`InvalidTransition`), slot closed, uniqueness race, idempotency-key reuse with a different body |
| 422 | body or params failed Pydantic validation |
| 429 | rate limit (OTP, login) |

## Errors (problem+json)

- Every error is `application/problem+json` with `type`, `title`, `status`, and a stable `code`
  (`slot_closed`, `out_of_stock`, `cod_not_allowed`, `otp_expired`). `title` is a full,
  human sentence in the language chosen by `Accept-Language` (`en` or `te`).
- The web shows `title` verbatim and branches on `code`, never on the text.
- (Invora returns FastAPI's `{"detail": "…"}`; the "full sentence the UI shows verbatim" rule is
  kept, the envelope is DiviMart's.)

## Request and response models

- Every route declares `response_model=` **and** a matching return annotation.
- Suffixes: `XxxIn` / `XxxRequest` for bodies, `XxxUpdate` for partial updates, `XxxOut` for
  responses. Lists return `Page[XxxOut]`.
- Never return an ORM object without a response model; never expose a field the screen doesn't
  need. A customer-facing response never contains another customer's data or the COD-defaulter
  flag.
- **Money is `xxx_paise: int`.** No currency field (INR only), never a float, never a pre-formatted
  string. **Time is `xxx_at`, ISO 8601 UTC.**
- Products always carry both `name_en` and `name_te`.

## Pagination

Cursor-based (`?cursor=&limit=`, default 20, max 100) for every list endpoint. No `OFFSET`
pagination on growing tables.

## Idempotency

`POST /orders`, `POST /payments/*`, rider actions and refunds require an `Idempotency-Key`
header (UUID v4). The stored response is replayed for 24 h on a repeat with the same body; a repeat
with a different body is a 409.

## Authorization

- Gate with `dependencies=[Depends(require_roles(Role.ADMIN))]`, **wrapped in `Depends`**: a bare
  `require_roles(...)` in the list silently does nothing (an Invora trap).
- Ownership checks (a customer reads only their own orders, a rider only their own batch) are in the
  service query, not after the fetch.
- A new role grant is a two-file change: the grants table and its line-by-line copy in the
  authorization test.
- A new router is not live until it is included in `main.py`; verify with `app.openapi()`.

## Writes

Every mutating handler: load (eager-loading what it reads) → mutate through the domain/state
machine → `audit.record(session, actor=actor, action="order.cancelled", …)` for admin and money
actions → defer any job in the same transaction → `await session.commit()` once.

## Webhooks

`/api/v1/webhooks/razorpay` authenticates by Razorpay signature, not by session. Store the raw event
in `webhook_event` first, deduplicate by event id, then process idempotently in the worker.
