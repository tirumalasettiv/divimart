---
paths:
  - "apps/**/*.{ts,tsx,py}"
  - "apps/web/messages/*.json"
---

# Naming conventions

One reference for every name in the codebase. Each row says where the rule came from: **Invora**
means copied unchanged, **Adapted** means changed for DiviMart (see
[invora-differences.md](invora-differences.md)), **DiviMart** means it comes from DiviMart's
architecture or project instructions.

## Frontend (Next.js, TypeScript)

| Thing | Convention | Example | Source |
|---|---|---|---|
| Files and folders | kebab-case | `cart-summary.tsx`, `lib/format-money.ts` | Invora |
| React components | PascalCase | `CartSummary`, `SlotBanner` | Invora |
| Hooks | `useXxx`, camelCase | `useCart`, `useOnlineStatus` | Invora |
| Functions, variables | camelCase | `formatPaise`, `cutoffAt` | Invora |
| Module constants | `UPPER_SNAKE` | `MAX_CART_LINES` | Invora |
| Types and interfaces | PascalCase, `type` preferred for unions and data shapes | `type ActionResult = …` | Invora |
| Server actions | `xxxAction` | `placeOrderAction`, `markDeliveredAction` | Invora |
| Route groups | `(group)` by audience | `app/[locale]/(customer)/cart/page.tsx` | DiviMart |
| Imports | app code via `@/`, never long relative paths | `import { api } from "@/lib/api"` | Invora |
| i18n message keys | dotted, `area.screen.element` | `cart.checkout.codNotAllowed` | Adapted |
| Test files | `<module>.test.ts(x)` | `format-money.test.ts` | Invora |

## Backend (Python, FastAPI)

| Thing | Convention | Example | Source |
|---|---|---|---|
| Modules, packages, functions, variables | `snake_case` | `service.py`, `place_order` | Invora |
| Classes | PascalCase | `OrderStatus`, `CodNotAllowed` | Invora |
| Module constants | `UPPER_SNAKE` | `OTP_TTL_SECONDS` | Invora |
| Private to a module | leading `_` | `_hash_otp` | Invora |
| Enums | `StrEnum`, PascalCase class, `UPPER_SNAKE` members whose value is the lowercase name stored in Postgres | `OrderStatus.OUT_FOR_DELIVERY = "out_for_delivery"` | Adapted |
| Route handlers | `async def verb_noun` (becomes the TS SDK function name) | `list_products`, `cancel_order` | Invora |
| Pydantic request bodies | `XxxIn` / `XxxRequest`; partial update `XxxUpdate` | `OrderIn`, `AddressUpdate` | Invora |
| Pydantic responses | `XxxOut`; lists `Page[XxxOut]` | `OrderOut`, `Page[ProductOut]` | Invora |
| Domain exceptions | PascalCase noun phrase, no `Error` suffix needed | `InvalidTransition`, `SlotClosed`, `CodNotAllowed` | Invora |
| Log events | dotted, lowercase, stable | `divimart.payments.webhook_rejected` | Invora |
| Audit actions | `noun.past_tense_verb` | `order.cancelled`, `customer.cod_defaulter_flagged` | Invora |
| Settings / env vars | `UPPER_SNAKE`, grouped by prefix | `RAZORPAY_KEY_ID`, `MSG91_AUTH_KEY` | Invora |
| Background tasks | `verb_noun`, module `tasks.py` | `close_due_slots`, `send_order_sms` | Adapted |

## API (REST)

| Thing | Convention | Example | Source |
|---|---|---|---|
| Base path | versioned `/api/v1` | `/api/v1/orders` | DiviMart (Invora is unversioned) |
| Resources | plural nouns, kebab-case | `/orders`, `/packing-slips` | Invora |
| Path ids | `{resource_id}` | `/orders/{order_id}/items` | Invora |
| State transitions | action sub-resource, `POST` | `POST /orders/{order_id}/cancel` | Invora |
| JSON fields | `snake_case` | `delivery_fee_paise`, `cutoff_at` | DiviMart |
| Money fields | suffix `_paise`, integer | `total_paise: 45000` | DiviMart |
| Time fields | suffix `_at`, ISO 8601 UTC | `placed_at: "2026-12-18T10:15:00Z"` | DiviMart |
| Date-only fields | suffix `_date` (or `_start`), `YYYY-MM-DD` in IST | `delivery_date: "2026-12-20"`, `week_start` | DiviMart |
| Booleans | `is_` / `has_` / `can_` prefix, or an adjective already boolean | `is_default`, `cod_eligible` | Adapted |
| Error codes | `snake_case` stable code in problem+json | `slot_closed`, `cod_not_allowed` | DiviMart |

## Database (PostgreSQL)

| Thing | Convention | Example | Source |
|---|---|---|---|
| Tables | singular `snake_case` | `product_variant`, `delivery_stop` | Invora |
| Reserved words | prefix to avoid them | `app_user`, `customer_order` (not `user`, `order`) | Invora + DiviMart |
| Join tables | `<a>_<b>` or a domain noun; never the same name as an enum type | `user_role_assignment` | Invora |
| Columns | `snake_case` | `mobile_e164` | Invora |
| Primary key | `id uuid` (UUID v7) | `id` | Adapted |
| Foreign keys | `<referenced_table>_id` (or a role name + `_id`) | `order_id`, `rider_id`, `collected_by_id` | Invora |
| Money | `bigint`, suffix `_paise`, `CHECK (… >= 0)` | `unit_price_paise` | DiviMart |
| Timestamps | `timestamptz`, suffix `_at` | `created_at`, `cutoff_at`, `deleted_at` | Invora + DiviMart |
| Booleans | `boolean NOT NULL DEFAULT …`, `is_` prefix or plain adjective | `is_default`, `cod_eligible` | Adapted |
| Enum types | singular `snake_case`, declared once | `order_status`, `payment_method` | Invora |
| Primary key constraint | `pk_<table>` | `pk_customer_order` | Invora |
| Foreign key constraint | `fk_<table>_<column>_<referred_table>` | `fk_order_item_order_id_customer_order` | Invora |
| Unique constraint | `uq_<table>_<columns>` | `uq_app_user_mobile_e164` | Invora |
| Check constraint | `ck_<table>_<name>` | `ck_customer_order_total_matches` | Invora |
| Indexes | `ix_<table>_<columns>`; purpose-named composites `ix_<table>_<purpose>` | `ix_customer_order_slot_status` | Invora |
| Migration files | `NNNN_snake_description.py`, `revision` = file stem | `0004_cod_defaulter_flag.py` | Invora |
