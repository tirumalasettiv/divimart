# API and worker

FastAPI modular monolith: one image run as two processes, `api` and `worker`. Conventions:
`docs/standards/backend-python.md`, `docs/standards/api-design.md` and `docs/standards/testing.md`.
Before touching a `models.py`, a `repository.py` or any query, read `alembic/CLAUDE.md`.

## Commands (run in `apps/api`)

| | |
| --- | --- |
| Install | `uv sync` |
| Run the whole stack | `make dev` at the repo root |
| Run only the API on :8000 | `uv run uvicorn divimart.main:create_app --factory --reload` |
| Test | `make test` at the repo root, or `uv run pytest` (see below) |
| One file | `uv run pytest tests/test_health.py` |
| One test | `uv run pytest -k <name>` |
| New migration | `uv run alembic revision --autogenerate -m "<title>" --rev-id NNNN_name` |
| Check | `uv run ruff check && uv run ruff format --check && uv run mypy` |

Outside Docker, settings come from `.env` at the repo root, and the app will not start without
`APP_ENV`: copy `.env.example` and set `APP_ENV=dev`. In Docker they are in
`infra/docker/compose.dev.yml`, so add each new setting to both. API docs are at `/api/v1/docs`.

Tests start their own throwaway Postgres. With Colima, `uv run pytest` first needs
`export DOCKER_HOST=$(docker context inspect --format '{{.Endpoints.docker.Host}}')` and
`export TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE=/var/run/docker.sock`; `make test` sets both.

## Structure

- `worker.py` runs the jobs in each module's `tasks.py`; a new tasks file must be added to its
  `TASK_MODULES`. Queue a job with `core/jobs.defer`, which joins the request's transaction.
- SMS, payments and picture storage go through `integrations/`. For the first two only the dev
  stand-ins exist: `sms_log.py` and `SimulatedRazorpay`. Settings refuses both outside dev.
- Text a customer with `notifications.queue`: it joins the transaction and sends each event once.
- What an admin can change while the shop runs is one row in `core/app_settings.py`, not a setting in
  `core/config.py`.
- Admin routes are in `modules/admin/`, one file per area, and call the other modules' services.
- `main.py` is an app factory, so tests pass their own `Settings`. `core/` holds shared plumbing.
- Each business area is a package in `modules/<name>/` that calls other modules only through their
  `service.py`. "Module boundaries" in `docs/architecture.md` lists which tables each one owns and
  which modules it may call.
- The weekly cutoff is data, not cron: the worker checks every minute and closes any slot whose
  `cutoff_at` has passed.

## Rules

- Every route declares its roles: `dependencies=[CUSTOMER]`, `[Depends(require_roles(...))]` or
  `[PUBLIC]`, from `core/deps.py`. A test fails on a route with none.
- Every money or stock write goes through `core/idempotency.run_once`.
- A customer route that writes also needs `ACTIVE_ACCOUNT` (`modules/auth/deps.py`). A test checks it.
- Lock rows in this order: slot, order, payment, then packs by id. `tests/test_races.py` holds the
  cases that went wrong without it.
- Raise a subclass of `ApiError` with an English and a Telugu title; the web shows it word for word.
- After changing a route or a schema, run `make api-client` at the repo root.
- Webhooks are verified on the raw body before parsing, stored once, then processed by the worker.
- `core/logging.py` redacts by field name and pattern but cannot spot an address in free text, so log
  values as named fields. The tests in `tests/test_logging.py` must stay green.
- Pytest turns every warning into an error.
