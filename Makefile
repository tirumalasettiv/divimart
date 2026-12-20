# The tests start their own Postgres, and their library does not read Docker's contexts.
DOCKER_HOST_URL = $(shell docker context inspect --format '{{.Endpoints.docker.Host}}')
export TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE := /var/run/docker.sock

COMPOSE := docker compose -f infra/docker/compose.dev.yml

# Docker's own builder: the one selected on this machine may belong to another project.
export BUILDX_BUILDER := default

.PHONY: dev test seed stop admin rider api-client

dev:
	mkdir -p temp
	$(COMPOSE) up --build --watch

test:
	cd apps/api && DOCKER_HOST=$(DOCKER_HOST_URL) uv run pytest
	pnpm install --frozen-lockfile
	pnpm test

seed:
	$(COMPOSE) run --rm seed
	$(COMPOSE) run --rm --build migrate

# Makes an existing account an admin: make admin MOBILE=9876543210
admin:
	$(COMPOSE) exec -T api python -m divimart.set_role "$(MOBILE)" admin

# Makes an existing account a rider: make rider MOBILE=9876543210 NAME="Ravi Kumar"
rider:
	$(COMPOSE) exec -T api python -m divimart.set_role "$(MOBILE)" delivery "$(NAME)"

# Run after changing a route or a schema.
api-client:
	cd apps/api && uv run python -m divimart.openapi
	pnpm --filter web api:generate

stop:
	$(COMPOSE) down
