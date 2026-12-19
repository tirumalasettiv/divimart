# Claude files

Which instruction files Claude Code reads in this project, when it reads them, and what happens when
they disagree. Based on the
[official documentation](https://code.claude.com/docs/en/memory), checked on 2026-12-19.

## The files

Files marked "at launch" are listed in the order Claude reads them.

| File | Use | Loaded | In git |
| --- | --- | --- | --- |
| `~/.claude/CLAUDE.md` | Personal preferences for every project | At launch | No |
| `~/.claude/rules/*.md` | Personal rules, one topic per file; today only `context7.md` (look up current library docs) | At launch | No |
| `CLAUDE.md` | Rules for the whole project | At launch | Yes |
| `CLAUDE.local.md` | Personal notes about this project and this machine | At launch, right after `CLAUDE.md` | No |
| `apps/web/CLAUDE.md` | Web app commands, structure and rules | When Claude first opens or edits a file in `apps/web` | Yes |
| `apps/api/CLAUDE.md` | API and worker commands, structure and rules | When Claude first opens or edits a file in `apps/api` | Yes |
| `apps/api/alembic/CLAUDE.md` | Database status and migration approach | When Claude first opens or edits a file in `apps/api/alembic` | Yes |
| `.claude/rules/*.md` | Coding standards, see below | When Claude first opens or edits a matching file | Yes |

This assumes Claude Code is started at the repository root. Started inside `apps/api`, it loads both
the root files and `apps/api/CLAUDE.md` at launch.

### Coding standards

The files in `.claude/rules/` are symlinks (shortcuts) to `docs/standards/`, so there is one copy to
edit. The `paths` list at the top of each standard decides when it loads.

| Standard | Loads for |
| --- | --- |
| `naming.md` | Any TypeScript or Python file in `apps`, and the web text files |
| `frontend.md` | Everything in `apps/web` |
| `backend-python.md` | Python files in `apps/api` |
| `api-design.md` | Routers, schemas, `main.py`, the shared API files in `core` and the generated web client |
| `database.md` | Models, repositories, services and migrations |
| `testing.md` | Everything in a `tests` folder in `apps` |

A brand-new file can load its standard only as it is first written, so the `CLAUDE.md` files also
link to the standards. The other files in `docs/standards/` are reference material and never load
automatically.

### Similar names that work differently

| File | How it works |
| --- | --- |
| `MEMORY.md` at the repository root | A normal project document with product rules. Claude reads it only when it chooses to or is asked. |
| `~/.claude/projects/<project>/memory/MEMORY.md` | Claude's own notes between sessions. The first 200 lines or 25 KB load at launch. None exist yet. |

## When the files do not conflict

They add up. Claude Code joins every loaded file together, and all the instructions apply at the same
time. No file replaces another.

Example: while editing a web page, Claude follows the personal preferences, the project rules, the
local notes and the web app rules together.

## When the files conflict

Claude Code has no fixed rule for choosing a winner. More specific files are read later, but that
only sets the order. The documentation says Claude may pick either instruction, so a conflict has to
be fixed, not relied on.

To avoid conflicts here:

1. Each rule lives in one file where possible: the narrowest one that covers everywhere it applies.
   The few rules every change must follow are in the root `CLAUDE.md` even if a standard explains them.
2. An exception says so in words. The root `CLAUDE.md` does this for the stack and hosting, which
   differ from the personal defaults.
3. For the documents, the root `CLAUDE.md` sets the order: the implementation plan first, then
   `docs/architecture.md`, then `docs/standards/`.
4. An instruction typed in the chat is the clearest way to settle a conflict for the current session.

### Guidance, not enforcement

These files guide Claude but do not enforce anything. Something that must never happen needs a hook
(a script that runs before an action and can block it) or a permission setting.

## Useful commands

| Command | What it does |
| --- | --- |
| `/memory` | Lists the instruction files and opens them for editing |
| `/doctor prompt-audit` | Looks for outdated or conflicting instructions and suggests fixes |
