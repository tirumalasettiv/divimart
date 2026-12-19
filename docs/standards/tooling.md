# Reference tooling configuration

Invora's configs, adapted for DiviMart. The repo has no application code yet, so these are the
starting point for the Phase 0 scaffold rather than files to commit now. `.editorconfig` is already
at the repo root.

## Python (`apps/api/pyproject.toml`)

```toml
[tool.ruff]
line-length = 100
target-version = "py313"   # Python 3.13 decided 2026-12-19; set requires-python = ">=3.13"
src = ["src"]

[tool.ruff.format]
docstring-code-format = true

[tool.ruff.lint]
# Same rule set as Invora: pycodestyle, pyflakes, isort, pyupgrade, bugbear, simplify, async,
# ruff-specific, bandit (security), pytest style.
select = ["E", "F", "I", "UP", "B", "SIM", "ASYNC", "RUF", "S", "PT"]
# Intentional UI copy characters (₹ is not a confusable, but en dash and × are).
allowed-confusables = ["–", "×"]

[tool.ruff.lint.isort]
known-first-party = ["divimart"]

[tool.ruff.lint.per-file-ignores]
"**/tests/**" = ["S101", "S105", "S106"]   # assert, test passwords/tokens

[tool.mypy]
python_version = "3.13"
strict = true               # Invora is non-strict; DiviMart architecture asks for strict
plugins = ["pydantic.mypy"]
warn_unused_ignores = true
warn_redundant_casts = true

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

Package manager: **uv** (`uv sync --locked`, `uv run …`), with `uv.lock` committed. Pin the
version in `.python-version` (`3.13`).

## Node

Node 24 LTS (decided 2026-12-19), pinned in `.nvmrc` (`24`) and `"engines": { "node": ">=24" }`,
with pnpm pinned through `packageManager` in the root `package.json`.

## TypeScript (`apps/web/tsconfig.json`)

Keep Next's generated defaults with `"strict": true`, `"noEmit": true`,
`"moduleResolution": "bundler"`, `"isolatedModules": true` and the `@/*` path alias. Consider adding
`"noUncheckedIndexedAccess": true` from day one (cheap now, painful to retrofit).

## ESLint (`apps/web/eslint.config.mjs`)

Flat config extending `next/core-web-vitals` and `next/typescript`, ignoring `.next/`, `out/`,
`build/`, `next-env.d.ts` and the generated API client.

## Prettier

Invora has no Prettier config; DiviMart's architecture lists Prettier. Use defaults plus
`prettier-plugin-tailwindcss` for class ordering, and let ESLint own correctness, Prettier own
formatting.

## pre-commit (`.pre-commit-config.yaml`)

Fast local checks only; types, tests and builds run in CI.

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-yaml
      - id: check-json
        exclude: ^apps/web/tsconfig\.json$   # JSONC is valid for tsc, not a strict parser
      - id: check-toml
      - id: check-merge-conflict
      - id: check-added-large-files
        args: [--maxkb=1024]
      - id: detect-private-key
  - repo: local   # ruff from apps/api's lockfile, so the hook and CI never disagree on version
    hooks:
      - id: ruff-check
        name: ruff check
        entry: uv run --project apps/api ruff check --config apps/api/pyproject.toml --fix
        language: system
        types: [python]
        files: ^apps/api/
      - id: ruff-format
        name: ruff format
        entry: uv run --project apps/api ruff format --config apps/api/pyproject.toml
        language: system
        types: [python]
        files: ^apps/api/
```

Add a secret scanner (gitleaks) hook as well: DiviMart handles Razorpay and MSG91 keys.

## CI (`.github/workflows/ci.yml`)

Three jobs, as in Invora:

1. **API**: `uv sync --locked`, `ruff check`, `ruff format --check`, `mypy`, `pytest` (with Docker
   available for testcontainers).
2. **Web**: `pnpm install --frozen-lockfile`, typecheck, lint, unit tests, `next build`.
3. **Contract**: export OpenAPI from the API, regenerate the TS client, and fail if
   `git diff --exit-code` shows the committed client is stale.

Set `permissions: contents: read` and a `concurrency` group that cancels superseded runs.

## Hard limits for Claude Code (`.claude/settings.json`)

Invora enforces its never-do rules through `settings.json` deny/ask lists rather than prose alone.
When DiviMart adds a `CLAUDE.md`, mirror that: deny edits to generated client files and to applied
migrations; ask before `git push`, `terraform apply`, and any command that resets a database.
