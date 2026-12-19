# Hook types

A hook is something Claude Code runs automatically at a fixed moment. Each hook has two parts: the
**event** (when it runs) and the **handler** (how it runs). Based on the
[official documentation](https://code.claude.com/docs/en/hooks), checked on 2026-12-19.

The examples are ideas for DiviMart. Only the two marked **in use** are set up; they are described in
[claude-files.md](claude-files.md#hooks-in-this-project).

## Which one to choose

| I want to | Use |
| --- | --- |
| Stop or approve an action before it happens | `PreToolUse` |
| React to a file Claude just changed | `PostToolUse` |
| Give Claude information at the start | `SessionStart` |
| Check the work before Claude finishes | `Stop` |
| Get an alert when Claude needs me | `Notification` |

## Events: when a hook runs

"Can block" means the hook can stop the action or send Claude back to work.

### Session

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `SessionStart` | A session starts, resumes, or continues after `/clear` or compaction | No | 1. Show Claude the current branch and uncommitted files.<br>2. Warn if `.env` is missing. |
| `SessionEnd` | A session ends | No | 1. Clear the `temp/` screenshots folder.<br>2. Save the session length to a log. |
| `Setup` | Claude Code starts with `--init-only`, or with `--init` or `--maintenance` in `-p` mode | No | 1. Run `uv sync` and `pnpm install` on a new machine.<br>2. Create `.env` from `.env.example`. |
| `InstructionsLoaded` | A `CLAUDE.md` or rules file loads | No | 1. Record which rules loaded, as was done to test [rules-files.md](rules-files.md).<br>2. Log when `database.md` loads. |

### Your messages

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `UserPromptSubmit` | You send a message, before Claude reads it | Yes | 1. Stop a message that contains a Razorpay live key.<br>2. Add the current task id from `scratchpad.md`. |
| `UserPromptExpansion` | A command you typed, such as `/init`, turns into a prompt | Yes | 1. Block a deploy command during the proof of concept.<br>2. Log which commands are used. |
| `PreSkillShellCommand` | A skill is about to run its built-in shell command | Yes | 1. Block commands that use the network.<br>2. Log each command. |

### Tools (reading, editing and running commands)

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `PreToolUse` | Before a tool runs | Yes | 1. **In use:** ask the owner before a force-push or dropped table.<br>2. Block edits to the generated API client in `src/lib/api/`. |
| `PermissionRequest` | A tool call needs a permission decision | Yes, through its JSON reply | 1. Approve `uv run pytest` automatically.<br>2. Refuse any request to edit `.env`. |
| `PermissionDenied` | Auto mode refuses a tool call | No | 1. Log what was refused.<br>2. Tell Claude it may retry a safe command. |
| `PostToolUse` | After a tool succeeds | No, but it can give Claude feedback | 1. **In use:** format and check each edited file.<br>2. Remind Claude to regenerate the API client after a `schemas.py` edit. |
| `PostToolUseFailure` | After a tool fails | No, but it can give Claude feedback | 1. Suggest `colima start` when Docker cannot connect.<br>2. Log failed test commands. |
| `PostToolBatch` | After a group of parallel tool calls finishes | Yes | 1. Run type checks once after several edits.<br>2. Stop if too many files changed at once. |

### End of a reply

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `Stop` | Claude finishes a reply | Yes | 1. Send Claude back if the tests fail.<br>2. Check that new web text is in `en.json`. |
| `StopFailure` | A reply ends because of an API error | No | 1. Alert you when a usage limit is hit.<br>2. Log the error type. |
| `Interrupt` | A reply is interrupted | No | 1. Log what was interrupted.<br>2. Stop a test server the hook scripts started. |
| `Notification` | Claude Code sends a notification, such as waiting for your approval | No | 1. Play a sound when Claude needs you.<br>2. Show a desktop message when Claude is idle. |
| `MessageDisplay` | Claude's text is being shown | No | 1. Hide mobile numbers on screen.<br>2. Shorten long file paths on screen. |

### Subagents and tasks

A subagent is a separate Claude helper started for part of the work.

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `SubagentStart` | A subagent starts | No | 1. Give it the key DiviMart rules.<br>2. Log how many are started. |
| `SubagentStop` | A subagent finishes | Yes | 1. Send it back if its report names no files.<br>2. Require tests to pass first. |
| `TaskCreated` | A task is added to Claude's task list | Yes | 1. Require a plan id such as `P0-DEV-02`.<br>2. Refuse tasks that are postponed. |
| `TaskCompleted` | A task is being marked complete | Yes | 1. Require the API tests to pass.<br>2. Require its status in `scratchpad.md`. |
| `TeammateIdle` | A member of an agent team is about to stop working | Yes | 1. Keep it working while tests fail.<br>2. Ask for a summary first. |

### Files, folders and settings

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `FileChanged` | A watched file changes on disk | No | 1. Show a message when `.env` changes.<br>2. Run `pnpm install` when `pnpm-lock.yaml` changes. |
| `ConfigChange` | A settings file changes during a session | Yes | 1. Log changes to `.claude/settings.json`.<br>2. Refuse a change that removes the guard hook. |
| `CwdChanged` | Claude moves to another folder | No | 1. Load the right Python environment in `apps/api`.<br>2. Switch the Node version from `.nvmrc`. |
| `DirectoryAdded` | You add a folder to the session | No | 1. Log the folder.<br>2. Install its packages. |
| `WorktreeCreate` | A worktree (a second copy of the project folder) is created; the hook replaces the normal git step | Yes | 1. Create it and copy `.env` in.<br>2. Create it on a short-lived task branch. |
| `WorktreeRemove` | A worktree made by a `WorktreeCreate` hook is removed | Yes | 1. Stop its containers first.<br>2. Save its test reports. |

### Context and model

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `PreCompact` | Before the conversation is summarised to free space | Yes | 1. Save a copy of the conversation.<br>2. Block automatic compaction in the middle of a migration. |
| `PostCompact` | After it is summarised | No | 1. Save the summary to a file.<br>2. Log how often it happens. |
| `PreModelSwitch` | Before the model changes | Yes | 1. Block a costly model.<br>2. Allow only approved models. |
| `PostModelSwitch` | After the model changes | No | 1. Log the new model.<br>2. Show a cost reminder. |

### Connected tools (MCP servers)

An MCP server connects Claude to an outside tool, such as a documentation search.

| Event | When it runs | Can block | Examples |
| --- | --- | --- | --- |
| `Elicitation` | A connected tool asks you for input | Yes | 1. Refuse requests for passwords.<br>2. Fill in the project name automatically. |
| `ElicitationResult` | You answered, before the answer is sent | Yes | 1. Block an answer that contains a mobile number.<br>2. Log that an answer was sent. |

## Handlers: how a hook runs

| Handler | What it does | Use it when | Examples |
| --- | --- | --- | --- |
| `command` | Runs a script on this machine | The check follows fixed rules. Best default: quick, free and predictable. | 1. `guard_commands.py` before Bash commands.<br>2. `check_edited_file.py` after edits. |
| `http` | Sends the event to a web address | Another service must record or decide. It can send code and messages off this machine. | 1. Post approvals to a team audit service.<br>2. Ask a local policy service on `localhost`. |
| `mcp_tool` | Calls a tool on a connected MCP server | A connected tool already does the job | 1. Scan an edited file with a security tool.<br>2. Post to a team chat when a task completes. |
| `prompt` | Asks a Claude model one yes or no question | The check needs judgement, not fixed rules. Each run uses tokens. | 1. "Does this command touch production?"<br>2. "Did Claude finish everything that was asked?" |
| `agent` | Starts a subagent that can read files before it decides | The check needs to look through the code. Experimental, and the slowest. | 1. Check that every new route declares its roles.<br>2. Check that a new table has a migration. |

Not every handler works with every event:

- `Setup` accepts only `command`. `SessionStart` accepts `command` and `mcp_tool`.
- `prompt` and `agent` work with `UserPromptSubmit`, `UserPromptExpansion`, `PreToolUse`,
  `PermissionDenied`, `PostToolUse`, `PostToolUseFailure`, `PostToolBatch`, `Stop`, `SubagentStop`,
  `TaskCreated`, `TaskCompleted` and `TeammateIdle`. `PermissionRequest` also accepts `prompt`.
- All other events accept `command`, `http` and `mcp_tool`.

## What a hook looks like

Hooks go in `.claude/settings.json`. `matcher` narrows the event, here to one tool or one way of
starting.

A `command` hook that shows Claude the branch and uncommitted files in a new session:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup",
        "hooks": [{ "type": "command", "command": "git status --short --branch" }]
      }
    ]
  }
}
```

A `prompt` hook that judges a command before it runs:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "prompt",
            "prompt": "Block this command if it could change a production system: $ARGUMENTS",
            "continueOnBlock": true
          }
        ]
      }
    ]
  }
}
```
