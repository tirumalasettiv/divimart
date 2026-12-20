# One image for both processes. The default command is the API; the worker runs
# `python -m divimart.worker`.
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# uv installs everything here. pip would only bring old copies of other packages along.
RUN useradd --create-home app && pip uninstall --yes --root-user-action=ignore pip

# Same path as in the repo: config.py finds the repo root by counting folders up.
WORKDIR /app/apps/api
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY apps/api/alembic.ini ./
COPY apps/api/alembic alembic
COPY --chown=app:app apps/api/src src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev

ENV PATH="/app/apps/api/.venv/bin:$PATH"
USER app
CMD ["uvicorn", "divimart.main:create_app", "--factory", "--host", "0.0.0.0"]
