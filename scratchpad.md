# Scratchpad

Working notes, in-progress state and next steps. Durable decisions go in `MEMORY.md`.

## Current state (2026-12-19)

- No application code yet. Phase 0 build is on hold until the owner gives the go-ahead.
- Repo holds the source-of-truth docs (exported from Claude Docs), coding standards and design previews:
  - `docs/architecture.md`, `docs/implementation-plan.md`, `docs/test-cases.md`
  - `docs/standards/` and `.editorconfig`
  - `design/` (customer app previews; D-Mix is the working direction)
- Task status in `docs/implementation-plan.md`: every task is Open.

## Known gaps

- `docs/implementation-plan.md` (Phase 2 gate) and `docs/test-cases.md` (served pincodes) still name Challapalli; the owner replaced it with Nizampatnam on 2026-12-19. Fix in the Claude Docs, then re-export. Nizampatnam's pincode needs confirming.
- Python 3.13 / Node 24 decision is reflected in `docs/architecture.md`; check the plan and test cases when re-exporting.
- Actor FK naming (`collected_by` vs `collected_by_id`) still open in the standards.

## Next steps

1. Owner picks the final design direction (leaning D).
2. On go-ahead, start Phase 0 with P0-DEV-01 (scaffold) and add a `CLAUDE.md` pointing at the docs and standards.
