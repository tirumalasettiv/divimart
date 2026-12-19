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

- Nizampatnam's pincode (522314) and Nagayalanka's (521120) are placeholders to confirm before the pilot.
- Actor FK naming (`collected_by` vs `collected_by_id`) still open in the standards.

## Next steps

1. Owner picks the final design direction (leaning D).
2. On go-ahead, start Phase 0 with P0-DEV-01 (scaffold) and add a `CLAUDE.md` pointing at the docs and standards.
