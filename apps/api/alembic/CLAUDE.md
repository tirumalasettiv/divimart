# Database

PostgreSQL 18, async SQLAlchemy 2 and Alembic. Conventions for tables, queries, transactions and
migrations are in `docs/standards/database.md`. Table definitions are under "Data model" in
`docs/architecture.md`.

Nothing is built yet: the database container comes with P0-DEV-02 and the first migration with
P0-DEV-03.

- A module reads and writes only the tables it owns, listed under "Module boundaries" in
  `docs/architecture.md`.
- Migrations expand, then contract: add the new shape, move the data, and remove the old shape in a
  later release.
