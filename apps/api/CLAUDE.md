# API and worker

FastAPI modular monolith: one image run as two processes, `api` and `worker`. Conventions:
`docs/standards/backend-python.md`, `docs/standards/api-design.md` and `docs/standards/testing.md`.
Before touching a `models.py`, a `repository.py` or any query, read `alembic/CLAUDE.md`.

## Commands (run in `apps/api`)

| | |
| --- | --- |
| Install | `uv sync` |
| Run on :8000 | `uv run uvicorn divimart.main:create_app --factory --reload` |
| Test | `uv run pytest` |
| One file | `uv run pytest tests/test_health.py` |
| One test | `uv run pytest -k <name>` |
| Check | `uv run ruff check && uv run ruff format --check && uv run mypy` |

Settings come from `.env` at the repo root, and the app will not start without `APP_ENV`: copy
`.env.example` and set `APP_ENV=dev`. API docs are at `/api/v1/docs`.

## Structure

- `main.py` is an app factory, so tests pass their own `Settings`. `core/` holds shared plumbing.
- Each business area is a package in `modules/<name>/` that calls other modules only through their
  `service.py`. "Module boundaries" in `docs/architecture.md` lists which tables each one owns and
  which modules it may call.
- The weekly cutoff is data, not cron: the worker checks every minute and closes any slot whose
  `cutoff_at` has passed.

## Rules

- Every route declares its roles with `require_roles(...)` (built in P0-DEV-03).
- Webhooks are verified on the raw body before parsing, stored once, then processed by the worker.
- `core/logging.py` redacts by field name and pattern but cannot spot an address in free text, so log
  values as named fields. The tests in `tests/test_logging.py` must stay green.
- Pytest turns every warning into an error.
