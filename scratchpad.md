# Scratchpad

Working notes, in-progress state and next steps. Durable decisions go in `MEMORY.md`.

## Current state (2026-12-19)

- Owner gave the go-ahead for a local-only POC: build and test everything on a laptop first, no cloud
  services, domain, real SMS or live payments.
- P0-DEV-01 (scaffold) is complete on branch `p0-dev-01-monorepo-scaffold`. Every other task is Open.
- Postponed until the POC is proven locally: all P0-INF tasks, P0-CI-02, P0-AUTH-06, P1-OPS-01. DLT
  registration and Razorpay KYC are postponed too, which delays a real launch but not the POC.
- Repo holds the source-of-truth docs (exported from Claude Docs), coding standards and design previews:
  - `docs/architecture.md`, `docs/implementation-plan.md`, `docs/test-cases.md`
  - `docs/standards/` and `.editorconfig`
  - `docs/adr/` (owner's technical decisions)
  - `docs/design/` (customer app previews; D-Mix is the working direction)

## Known gaps

- Nizampatnam's pincode (522314) and Nagayalanka's (521120) are placeholders to confirm before the pilot.

## Next steps

1. Owner picks the final design direction (leaning D).
2. P0-DEV-02: local containers (Postgres, Valkey, MinIO), `make dev`, `make test` and a seed script.
