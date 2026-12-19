"""PreToolUse hook: asks the owner before a command that CLAUDE.md says needs their approval.

It catches ordinary mistakes, not deliberate evasion: a command hidden in a script is not seen.
"""

from __future__ import annotations

import json
import re
import shlex
import sys

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", re.DOTALL | re.MULTILINE)
DESTRUCTIVE_SQL = re.compile(r"\b(drop\s+(table|column|database|schema)|truncate)\b", re.IGNORECASE)
OPTIONS_WITH_VALUE = {
    "-C",
    "-c",
    "-f",
    "-p",
    "--file",
    "--project-name",
    "--git-dir",
    "--work-tree",
}


def simple_commands(command: str) -> list[list[str]]:
    """Split a shell command line into argument lists, one per simple command."""
    text = HEREDOC.sub(r"\3", command).replace("\\\n", " ").replace("\n", " ; ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        tokens = re.findall(r"[;&|()]+|[^\s;&|()]+", text)
    commands: list[list[str]] = [[]]
    for token in tokens:
        if token and set(token) <= set(";&|()"):
            commands.append([])
        else:
            commands[-1].append(token)
    return commands


def arguments_after(program: str, tokens: list[str]) -> list[str]:
    """Return the subcommand and its arguments, without the program's own leading options."""
    if program not in tokens:
        return []
    rest = tokens[tokens.index(program) + 1 :]
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in OPTIONS_WITH_VALUE else rest[1:]
    return rest


def reason_to_ask(command: str) -> str | None:
    if re.search(r"\bpsql\b", command) and DESTRUCTIVE_SQL.search(command):
        return "This drops or empties database tables."
    for tokens in simple_commands(command):
        git = arguments_after("git", tokens)
        if git[:1] == ["push"] and any(
            re.match(r"--force|--mirror|-[a-zA-Z]*f|\+", arg) for arg in git[1:]
        ):
            return "This force-pushes, which can erase work on GitHub."
        if "--no-verify" in git or (
            git[:1] == ["commit"] and any(re.match(r"-[^-mFCct]*n", arg) for arg in git[1:])
        ):
            return "This skips the git checks."
        if arguments_after("terraform", tokens)[:1] in (["apply"], ["destroy"]):
            return "This changes real cloud services, which are postponed for the proof of concept."
        if arguments_after("alembic", tokens)[:2] == ["downgrade", "base"]:
            return "This removes every database table."
        docker = arguments_after("docker", tokens)
        compose = arguments_after("docker-compose", tokens)
        if docker[:1] == ["compose"]:
            compose = arguments_after("compose", tokens)
        if docker[1:2] == ["prune"] or docker[:2] == ["volume", "rm"]:
            return "This deletes Docker data, which other projects on this machine may share."
        if compose[:1] == ["down"] and {"-v", "--volumes"} & set(compose):
            return "This deletes the local database and file storage."
    return None


def main() -> None:
    reason = reason_to_ask(json.load(sys.stdin)["tool_input"].get("command", ""))
    if reason:
        decision = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"{reason} The owner must approve it.",
        }
        json.dump({"hookSpecificOutput": decision}, sys.stdout)


if __name__ == "__main__":
    main()
