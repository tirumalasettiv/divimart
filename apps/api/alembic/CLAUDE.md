# Database

PostgreSQL 18, async SQLAlchemy 2 and Alembic. Conventions for tables, queries, transactions and
migrations are in `docs/standards/database.md`. Table definitions are under "Data model" in
`docs/architecture.md`.

`make dev` runs Postgres 18, applies the migrations as `divimart_owner` and adds sample products. The
API and worker connect as `divimart_app`, which cannot change the schema or edit `audit_log`. Every
process uses the psycopg 3 driver (ADR 0004).

- A module reads and writes only the tables it owns, listed under "Module boundaries" in
  `docs/architecture.md`.
- Import a new `models.py` in `src/divimart/models.py`, or Alembic will not see its tables. A test
  fails when the models and the migrations differ.
- Enum types, sequences and partial indexes need checking by hand after `--autogenerate`.
- Migrations expand, then contract: add the new shape, move the data, and remove the old shape in a
  later release.
