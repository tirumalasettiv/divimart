# Claude Code's built-in tools

A tool is an action Claude can take, such as reading a file or running a command. Claude picks tools
itself; you only use their names in settings, hooks and permission rules. Based on the
[official reference](https://code.claude.com/docs/en/tools-reference), checked on 2026-12-19.

The set you get depends on your plan, computer, model and settings. To see yours, ask Claude "What
tools do you have access to?".

## Files and commands

These do most of the work in this project.

| Tool | Purpose | DiviMart example |
| --- | --- | --- |
| `Read` | Reads a file, including images, PDFs and notebooks | Open `apps/api/src/divimart/main.py` |
| `Edit` | Changes part of a file | Add a route to a router |
| `Write` | Creates a file or replaces all of it | Create a new test file |
| `Bash` | Runs a terminal command | `uv run pytest` |
| `Monitor` | Runs a command in the background and reacts to each line it prints | Watch the API log for errors |
| `Glob` | Finds files by name. Off by default on Mac and Linux, where Claude uses `find` through `Bash` | Find every `*.test.tsx` |
| `Grep` | Searches inside files. Off by default on Mac and Linux, where Claude uses `grep` through `Bash` | Find uses of `cod_eligible` |
| `LSP` | Jumps to definitions, finds references and reports type errors, through a language server (a program that understands code) | Find everything that calls `create_app` |
| `NotebookEdit` | Edits cells in a Jupyter notebook | Not used here |
| `PowerShell` | Runs PowerShell commands, mainly on Windows | Not used here |

## Web

| Tool | Purpose | DiviMart example |
| --- | --- | --- |
| `WebSearch` | Searches the web | Find current Razorpay webhook guidance |
| `WebFetch` | Reads one web page. Claude may hand this to its built-in `web-fetch` helper | Read a Next.js release note |

## Planning and questions

| Tool | Purpose |
| --- | --- |
| `AskUserQuestion` | Asks you a multiple-choice question |
| `EnterPlanMode` | Starts planning before any code is written |
| `ExitPlanMode` | Shows you the plan for approval |
| `TaskCreate`, `TaskGet`, `TaskList`, `TaskUpdate` | Keep a checklist for longer work. Off by default on newer models |
| `TodoWrite` | Older checklist tool, off by default |

## Helpers and larger work

A subagent is a separate Claude helper with its own memory for one job.

| Tool | Purpose |
| --- | --- |
| `Agent` | Starts a subagent and returns its result |
| `SendMessage` | Sends a message to a subagent, a teammate or another of your sessions |
| `ListAgents` | Lists the agents and sessions Claude can message |
| `SubagentHandback` | Delivers a subagent's final report in auto mode |
| `TaskStop` | Stops a background task or agent |
| `Workflow` | Runs a script that coordinates many subagents |
| `Skill` | Runs a skill (a packaged set of instructions), such as `/init` |
| `ReportFindings` | Shows code review findings as a structured list |
| `REPL` | Runs JavaScript that Claude writes; only in Code Mode |

## Git worktrees and code hosts

A worktree is a second copy of the project folder on its own branch.

| Tool | Purpose |
| --- | --- |
| `EnterWorktree` | Creates a worktree and moves into it |
| `ExitWorktree` | Leaves it and keeps or removes it |
| `CodeHost` | Comments or re-runs checks on GitLab, Bitbucket or Azure DevOps during `/ship` or `/steward`. Not used here, as this project is on GitHub |

## Scheduling and notifications

| Tool | Purpose |
| --- | --- |
| `CronCreate`, `CronList`, `CronDelete` | Add, list and cancel scheduled prompts in the current session |
| `ScheduleWakeup` | Sets when the next round of a `/loop` runs |
| `RemoteTrigger` | Manages scheduled tasks that run in the cloud; used by `/schedule` |
| `PushNotification` | Sends a desktop or phone notification |

## Sharing

These send content off this computer.

| Tool | Purpose |
| --- | --- |
| `Artifact` | Publishes a page to claude.ai, private at first |
| `SendUserFile` | Sends a file to you in the Claude app |
| `ShareOnboardingGuide` | Uploads a team guide and returns a link; Team and Enterprise plans |

## Connected tools, plugins and skills

An MCP server connects Claude to an outside service. Its tools are not built in; their names start
with `mcp__`.

| Tool | Purpose |
| --- | --- |
| `ToolSearch` | Loads a tool's details only when needed |
| `ListMcpResourcesTool`, `ReadMcpResourceTool` | List and read what a connected service offers |
| `McpEvents` | Subscribes to events from a connected service |
| `WaitForMcpServers` | Waits for a service that is still connecting |
| `ListPlugins`, `SearchPlugins`, `SuggestPluginInstall` | List, search and suggest plugins; cloud sessions and the desktop app |
| `ListSkills`, `SearchSkills`, `SuggestSkills` | The same for skills |
| `propose_skills` | Shows new skills for you to review and save; some Projects and Cowork sessions |

## Session

| Tool | Purpose |
| --- | --- |
| `EndConversation` | Ends the session after sustained abuse, or when you ask and confirm |

## Removed

`TaskOutput` (Claude now reads the background task's output file) and `SendFeedback`.

## Which tools ask before acting

In the default permission mode:

| Action | Asks first? |
| --- | --- |
| Reading files in the project | No |
| Running commands | Yes, except a built-in list of read-only commands |
| Editing or creating files | Yes |

Other modes change this: auto mode has a safety check decide most actions, and bypass-permissions mode
approves almost everything.

## Controlling tools

| To | Use |
| --- | --- |
| Always allow, ask about or block a tool | A permission rule such as `Bash(uv run pytest *)` or `Read(.env)`, set with `/permissions` |
| Run a check before or after a tool | A hook, see [hook-types.md](hook-types.md) |

An `Edit(...)` rule also covers `Write` and `NotebookEdit`. Hooks use the plain tool name instead, which
is why this project's formatter hook lists both `Edit` and `Write`.
