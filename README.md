# DiviMart

Online grocery staples for Avanigadda, Nizampatnam, Repalle and Nagayalanka, ordered during the week
and delivered on Sunday. Next.js PWA, FastAPI, PostgreSQL, AWS Mumbai.

It is a proof of concept for now: everything is built and tested on a laptop, with no cloud services.

## Run it

Needs Python 3.13, `uv`, Node 24 and `pnpm`.

```sh
cp .env.example .env       # then set APP_ENV=dev
pnpm install && pnpm dev   # web app on http://localhost:3000
cd apps/api && uv run uvicorn divimart.main:create_app --factory --reload   # API on :8000
```

API docs are at <http://localhost:8000/api/v1/docs>. Test and check commands are in
[apps/web/CLAUDE.md](apps/web/CLAUDE.md) and [apps/api/CLAUDE.md](apps/api/CLAUDE.md).

## Find your way around

| I want to know | Read |
| --- | --- |
| How the system is designed | [docs/architecture.md](docs/architecture.md) |
| What to build next, and task status | [docs/implementation-plan.md](docs/implementation-plan.md) |
| How each feature is verified | [docs/test-cases.md](docs/test-cases.md) |
| How to write the code | [docs/standards/](docs/standards/README.md) |
| Why a technical choice was made | [docs/adr/](docs/adr/) |
| What the app should look like | [docs/design/](docs/design/README.md) |
| Which files guide Claude Code, and when they load | [docs/claude-files.md](docs/claude-files.md), [docs/rules-files.md](docs/rules-files.md) |
| Claude Code's built-in tools | [docs/claude-tools.md](docs/claude-tools.md) |
| Hook types, with examples | [docs/hook-types.md](docs/hook-types.md) |
| Product and payment rules at a glance | [MEMORY.md](MEMORY.md) |
| Current state and next steps | [scratchpad.md](scratchpad.md) |

The API is in `apps/api` and the web app in `apps/web`. `packages/api-contract` and `infra` come
later, as set out in the [repository layout](docs/architecture.md#repository-layout).
