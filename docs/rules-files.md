# Rules files

Every rules file Claude Code uses in this project, what triggers it and what it covers. For the
`CLAUDE.md` files and how everything combines, see [claude-files.md](claude-files.md).

## How a trigger works

- Each project rules file starts with a `paths` list. The file loads the first time in a session that
  Claude opens, edits or creates a file matching one of those paths. Viewing a single file with a
  command such as `cat` also counts.
- Several rules files can load for one file, and all of them apply together.
- A rules file without a `paths` list loads at the start of every session.
- For a brand-new file, the rules can load only as it is first written. The `CLAUDE.md` files
  therefore tell Claude to read the matching standard first.

## Project rules

These are in `.claude/rules/`, as symlinks (shortcuts) to `docs/standards/`. Edit the file in
`docs/standards/`; there is only one copy.

| Rules file | Triggered by | Covers |
| --- | --- | --- |
| [naming.md](standards/naming.md) | `apps/**/*.{ts,tsx,py}`<br>`apps/web/messages/*.json` | Names for files, code, API paths and fields, tables, columns, constraints and migrations |
| [frontend.md](standards/frontend.md) | `apps/web/**` | TypeScript, server and client components, data fetching, tokens, money and date display, offline use, accessibility, styling |
| [backend-python.md](standards/backend-python.md) | `apps/api/**/*.py`<br>`apps/api/pyproject.toml` | Python style and typing, async, module layout, money and time, errors, logging, security |
| [api-design.md](standards/api-design.md) | `apps/api/src/divimart/**/{router,schemas}.py`<br>`apps/api/src/divimart/main.py`<br>`apps/api/src/divimart/core/{deps,errors,health}.py`<br>`apps/web/src/lib/api/**`<br>`packages/api-contract/**` | Paths and verbs, status codes, error format, request and response models, pagination, idempotency, roles, webhooks |
| [database.md](standards/database.md) | `apps/api/alembic/**`<br>`apps/api/src/divimart/**/{models,repository,service}.py`<br>`apps/api/src/divimart/core/db*.py` | Tables and constraints, queries, stock reservation, transactions, migrations, connections |
| [testing.md](standards/testing.md) | `apps/**/tests/**` | Where tests go, how to write them, backend and end-to-end specifics |

In the paths, `**` means any number of folders, `*` means any name, and `{a,b}` means either one.

## Which rules load for a file

| File | naming | frontend | backend-python | api-design | database | testing |
| --- | --- | --- | --- | --- | --- | --- |
| Web page or component | Yes | Yes | | | | |
| Web text (`messages/en.json`) | Yes | Yes | | | | |
| Web test | Yes | Yes | | | | Yes |
| Generated API client (`src/lib/api/`) | Yes | Yes | | Yes | | |
| `router.py`, `schemas.py`, `main.py` | Yes | | Yes | Yes | | |
| `models.py`, `repository.py`, `service.py` | Yes | | Yes | | Yes | |
| Migration | Yes | | Yes | | Yes | |
| API test | Yes | | Yes | | | Yes |
| Files outside `apps` and `packages` | | | | | | |

The web component, `main.py`, `models.py` and API test rows were confirmed on 2026-12-19 by recording
what Claude Code loaded. The others follow from the same paths.

## Personal rules

| Rules file | Triggered by | Covers |
| --- | --- | --- |
| `~/.claude/rules/context7.md` | The start of every session, in every project | Look up current documentation before answering questions about a library or tool |

This file is on the owner's machine and is not in git.

## Not rules files

`README.md`, `tooling.md` and `invora-differences.md` in `docs/standards/` are reference material.
Nothing loads them automatically.

## Changing a rule or its trigger

- To change a rule, edit the file in `docs/standards/`.
- To change when it loads, edit the `paths` list at the top of that file and update the table above.
- To add a rules file, create it in `docs/standards/` with a `paths` list, then link it:
  `ln -s ../../docs/standards/<name>.md .claude/rules/<name>.md`
