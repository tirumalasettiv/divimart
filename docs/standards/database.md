---
paths:
  - "apps/api/alembic/**"
  - "apps/api/src/divimart/**/{models,repository,service}.py"
  - "apps/api/src/divimart/core/db*.py"
---

# Database conventions (PostgreSQL, SQLAlchemy 2 async, Alembic)

Applies to every `models.py`, `repository.py`, `service.py` and `apps/api/alembic/**`. Adapted from
Invora's `.claude/rules/database.md`, `db/base.py`, `db/types.py` and `/db-migration` skill.

**Alembic owns the schema. SQLAlchemy owns the queries.** Nothing else writes DDL.

## Modelling

- SQLAlchemy 2.0 typed declarative: `Mapped[...]` + `mapped_column(...)`. Each module's models live
  in its `models.py` and are imported by one aggregator so Alembic sees all metadata.
- Tables are **singular `snake_case`** (`product_variant`, `delivery_stop`). Avoid SQL reserved
  words with a prefix: `app_user`, `customer_order`. Mixins first:
  `class CustomerOrder(UUIDPk, Timestamps, Base)`.
- **Primary keys: `uuid`, UUID v7** (time-ordered, per the architecture), generated in Python
  (`uuid6`/`uuid_utils`) or by a Postgres 18 `uuidv7()` server default. Invora uses
  `gen_random_uuid()` (v4); DiviMart doesn't.
- **Every table has `created_at` and `updated_at`**, `timestamptz NOT NULL DEFAULT now()`;
  `updated_at` maintained on update. Never a naive `DateTime`; always `DateTime(timezone=True)`.
- Every foreign key states `ondelete=` explicitly and is indexed. Use `RESTRICT` for anything with
  money or order history (never cascade-delete an order, payment or audit row).
- **Constraint names come from one `NAMING_CONVENTION`** on `Base.metadata`; never hand-name a
  constraint inconsistently:

  ```python
  NAMING_CONVENTION = {
      "ix": "ix_%(table_name)s_%(column_0_N_name)s",
      "uq": "uq_%(table_name)s_%(column_0_N_name)s",
      "ck": "ck_%(table_name)s_%(constraint_name)s",
      "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
      "pk": "pk_%(table_name)s",
  }
  ```

  Purpose-named composite indexes are `ix_<table>_<purpose>` in `__table_args__`.
- **Enforce invariants in the database**: `NOT NULL`, `CHECK`, unique and partial unique indexes.
  Examples: `CHECK (price_paise > 0 AND price_paise <= mrp_paise)`,
  `CHECK (total_paise = subtotal_paise + delivery_fee_paise)`, a partial unique index for one
  default address per user (`WHERE is_default AND deleted_at IS NULL`), `UNIQUE (mobile_e164)`.
- **Money is `BIGINT` paise, column suffix `_paise`, with a `CHECK (… >= 0)`** (or `> 0` where zero
  is meaningless). No currency column: DiviMart is INR-only (Invora stores minor units plus a
  currency because it is multi-currency). Never `float`, `real` or `numeric` money.
- **Postgres enums are declared once** in `core/db_types.py`
  (`OrderStatusType = SAEnum(OrderStatus, name="order_status")`) so Alembic emits one `CREATE TYPE`
  even when two tables share it. Never inline an enum on a column.
- **A table may not share a name with an enum type**: every table creates a composite type of the
  same name. That is why Invora's join table is `user_role_assignment`, not `user_role`.
- Flags that drive business rules are data, not code: `category.cod_eligible`
  (boolean), `product.cod_eligible_override` (null inherits the category) and
  `customer_profile.cod_defaulter`. Each defaulter change writes a `cod_flag_event` row with its
  reason, actor and time, plus an audit row.
- Soft delete only where history must survive (addresses referenced by orders): `deleted_at
  timestamptz`, and partial indexes exclude deleted rows.
- Personal data (mobile numbers, addresses) lives in as few tables as possible so DPDP erasure and
  export requests have one place to look.

## Queries

- **Eager-load every relationship you read.** `selectinload` is the convention; touching a lazy
  relationship after the query raises `MissingGreenlet` under async. Consider `lazy="raise"` on
  relationships that should never load implicitly.
- A brand-new object isn't exempt: construct it with its collections given
  (`CustomerOrder(..., items=[])`), or a later access lazy-loads.
- No N+1 queries. Batch with `IN (...)` or a join.
- Keyset (cursor) pagination, not `OFFSET`, on growing tables.
- Queues and claims use `SELECT … FOR UPDATE SKIP LOCKED`. Stock reservation uses a single
  conditional `UPDATE product_variant SET reserved_qty = reserved_qty + :qty WHERE id = :id AND
  stock_qty - reserved_qty >= :qty`, never read-then-write in Python; zero rows updated means
  `out_of_stock`. Packing turns the reservation into a `stock_qty` decrement; cancel and expiry
  release it. Every change also writes a `stock_movement` row.
- Sums of money are `SUM(..._paise)` in SQL or `sum()` of ints in Python. Single currency, so no
  conversion step (Invora's cross-currency rule doesn't apply).
- Weekly schedule queries compare `timestamptz` columns; convert IST boundaries to UTC in
  `core/time.py`, never with string dates in SQL.

## Transactions

- The router owns the transaction and calls `commit()` once. `audit.record()` and job deferral never
  commit, so the change, its audit row and its job commit together or not at all.
- `audit_log` is **append-only**, enforced by privileges: the app's database role has only `INSERT`
  and `SELECT` on it. Never write a migration that updates or deletes audit rows.
- Every status change goes through the module's state machine; never assign a status column
  directly.

## Migrations

- Model change ⇒ a new revision `NNNN_snake_description.py` with `revision` equal to the filename
  stem and `down_revision` the previous stem. One head, reviewed in the PR.
- Never edit a migration that has run against a shared database (staging or prod); write a new one.
- **One statement per `op.execute()`**: asyncpg sends DDL as a prepared statement, which can't carry
  several commands. Prefer Alembic ops (`op.add_column`, `op.create_index`) where they fit.
- Write a downgrade unless the revision is genuinely irreversible, and then say so in the module
  docstring.
- Large-table changes are online-safe: add a nullable column, backfill in batches, then add
  `NOT NULL`; create indexes `CONCURRENTLY` in their own non-transactional revision.
- Dropping a table or column, or any destructive data change, needs explicit owner approval first
  (project rule).
- Never pass the database URL through `configparser` (`config.set_main_option`): a `%` in a
  percent-encoded password raises and prints the URL. `env.py` passes it straight to
  `create_async_engine`.
- Run every new migration against a throwaway local Postgres (Docker, same major version as RDS)
  with `alembic upgrade head`, then `downgrade -1` and `upgrade head` again, before it goes near
  staging.

## Connections

- Set the pool size explicitly with `max_overflow=0` so the total across API and worker tasks stays
  under the RDS connection limit.
- A crashed script can leave a backend `idle in transaction` holding row locks; `SKIP LOCKED`
  queues then silently process nothing. Check `pg_stat_activity` before assuming a queue is empty.
- asyncpg wants `?ssl=require` in the URL; psql wants `?sslmode=require`.
