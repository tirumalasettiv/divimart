# Testing conventions

Adapted from Invora's `.claude/rules/testing.md`. Test locations follow DiviMart's
`docs/architecture.md` (unit tests beside each backend module, integration tests under
`apps/api/tests/` against a real Postgres via testcontainers), not Invora's single root `tests/`
folder.

## Where tests live

| Suite | Path | Runner | Needs |
|---|---|---|---|
| Backend unit | `apps/api/src/divimart/modules/<name>/tests/test_<area>.py` | pytest + pytest-asyncio | nothing; pure domain and service logic |
| Backend integration and contract | `apps/api/tests/test_<area>.py` | pytest + testcontainers | Docker (a throwaway Postgres per run) |
| Web unit | `apps/web/src/**/<module>.test.ts(x)` or `apps/web/tests/unit/**` (pick one when scaffolding, then keep it) | Vitest | nothing |
| End to end | `apps/web/tests/e2e/<area>.test.ts` | Playwright, mobile viewport | running web + API + a throwaway database it may wipe |

Screenshots and debug artefacts go to a gitignored `temp/` folder, cleared before a commit.

## Writing tests

- One behaviour per test; the name states the behaviour
  (`test_cod_is_refused_for_a_flagged_defaulter`).
- Arrange, act, assert. Prefer `@pytest.mark.parametrize` / `test.each` over copy-pasted cases.
- Deterministic: no `sleep`, no wall-clock or network dependence, no reliance on test order. Freeze
  time for cutoff tests and cover the IST/UTC boundary (Friday 16:59 and 17:00 IST).
- Playwright: web-first assertions (`await expect(locator).toHaveText(...)`), never fixed timeouts.
  Locate by role and accessible name before test ids, and never by CSS structure.
- **A bug fix lands with the test that would have caught it.**
- Isolate tests from the developer's machine: construct `Settings(_env_file=None)` **and**
  `monkeypatch.delenv` any variable the code under test reads, so a local `.env` can't change the
  result.
- Test ids from DiviMart's test-case catalogue (`docs/test-cases.md`) go in the test docstring or
  title so coverage can be traced.

## Backend specifics

- Put `asyncio_mode = "auto"` in the pytest config, and make sure pytest's rootdir is the one that
  reads it. In Invora a misplaced config made **every async test silently skip**.
- The authorization grants table has a line-by-line copy in a test, so widening a grant is always a
  visible two-file change.
- A test fails if any route lacks a role dependency (architecture rule).
- Money tests assert exact integer paise, never approximate equality.
- Integration tests cover what offline tests can't: migrations applying to a real Postgres, check
  constraints, partial unique indexes, `SKIP LOCKED` behaviour, the append-only audit trigger.

## End-to-end specifics

- E2E runs only against a throwaway database. A reset script refuses to run unless `ENV` is local or
  test **and** an explicit `ALLOW_DB_RESET=true` is set; it never runs against staging or prod.
- Personas (customer, admin, rider) come from seeded test users; any test-only login shortcut is
  honoured only when `ENV` is local or test, and no screen exposes it.
- Split read-only tests (parallel against the seed) from write tests (each claims its own records).
- Default viewport is a mid-range Android phone (for example 360×800); run admin flows at desktop
  size as well.
