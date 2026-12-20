# DiviMart

Online grocery staples for Avanigadda, Nizampatnam, Repalle and Nagayalanka, ordered during the week
and delivered on Sunday. Next.js PWA, FastAPI, PostgreSQL, AWS Mumbai.

It is a proof of concept for now: everything is built and tested on a laptop, with no cloud services.

## Run it

Needs Docker with Compose, and about 4 GB of free Docker disk space.

| Command | What it does |
| --- | --- |
| `make dev` | Starts everything and reloads when you save a file. Ctrl+C stops it |
| `make seed` | Updates the tables and adds the sample products; `make dev` already does this |
| `make admin MOBILE=9876543210` | Makes an account that has signed up an admin. Needs `make dev` running; log in again to open `/admin` |
| `make rider MOBILE=9876543210 NAME="Ravi"` | Makes an account that has signed up a rider; log in again to open `/rider` |
| `make stop` | Removes the containers and keeps the data |
| `make test` | Runs the API and web tests. Also needs `uv`, Node 24 and `pnpm` |
| `make api-client` | Regenerates the web app's typed API client after an API change |

| On this machine | Address |
| --- | --- |
| Web app | <http://localhost:3000> |
| API docs | <http://localhost:8000/api/v1/docs> |
| File storage console (login `minioadmin` / `minioadmin`) | <http://localhost:9001> |
| Postgres, as `divimart_app` with no password | `localhost:5432/divimart` |
| Valkey | `localhost:6379` |
| Text messages the app would have sent | `temp/sms.log` |

To sign up, enter any Indian mobile number and read the code from `temp/sms.log`. Payments are
simulated: the app says so on the payment screen, and no money moves. Set `NEXT_PUBLIC_SUPPORT_PHONE`
before `make dev` to show the "Call DiviMart support" button.

To run one app without Docker, and for test and check commands, see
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

The API is in `apps/api` and the web app in `apps/web`. The local stack is in `infra/docker`.
`packages/api-contract` holds the API contract. `infra/terraform` comes later, as set out in the [repository layout](docs/architecture.md#repository-layout).
