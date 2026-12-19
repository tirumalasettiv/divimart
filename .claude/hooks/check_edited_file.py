"""PostToolUse hook: formats the file Claude just edited and reports what the linter finds.

Lint findings are reported, not auto-fixed: an automatic fix would delete an import that Claude adds
one edit before the code that uses it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).parents[2]).resolve()
API = ROOT / "apps/api"
WEB = ROOT / "apps/web"
PRETTIER_TYPES = {".ts", ".tsx", ".mts", ".mjs", ".css", ".json", ".md"}
ESLINT_TYPES = {".ts", ".tsx", ".mts", ".mjs"}


def commands_for(file: Path) -> tuple[Path, list[list[str]]]:
    if API in file.parents and file.suffix == ".py":
        ruff = ".venv/bin/ruff"
        return API, [[ruff, "format", "--quiet"], [ruff, "check", "--quiet"]]
    commands = []
    if WEB in file.parents:
        if file.suffix in PRETTIER_TYPES:
            commands.append(["node_modules/.bin/prettier", "--write", "--log-level=warn"])
        if file.suffix in ESLINT_TYPES:
            commands.append(["node_modules/.bin/eslint", "--max-warnings=0"])
    return WEB, commands


def main() -> None:
    file = Path(json.load(sys.stdin)["tool_input"]["file_path"]).resolve()
    if not file.is_file():
        return
    folder, commands = commands_for(file)
    findings = []
    for command in commands:
        if not (folder / command[0]).exists():
            findings.append(f"{command[0]} is not installed in {folder}; run the install command.")
            continue
        result = subprocess.run([*command, str(file)], cwd=folder, capture_output=True, text=True)
        if result.returncode:
            findings.append((result.stdout + result.stderr).strip())
    if findings:
        context = {
            "hookEventName": "PostToolUse",
            "additionalContext": f"Checks on {file.relative_to(ROOT)} found:\n"
            + "\n".join(findings),
        }
        json.dump({"hookSpecificOutput": context}, sys.stdout)


if __name__ == "__main__":
    main()
