#!/usr/bin/env python3
# pyright: strict
"""Codex SessionStart hook: load the context Claude Code gets automatically.

Codex reads AGENTS.md but does not expand Claude's `@path` imports, and it never
sees Claude's per-project auto-memory. This hook adds both as additionalContext:

- every `@path` line in ~/.claude/AGENTS.md and in each AGENTS.md (or CLAUDE.md)
  from the git root down to the session's cwd, expanded recursively;
- ~/.claude/projects/<project-key>/memory/MEMORY.md, with its directory so the
  linked topic files can be opened on demand.

It prints nothing when there is nothing to add.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import TextIO, TypedDict, cast

MAX_IMPORT_DEPTH = 5
IMPORT_LINE = re.compile(r"^@(\S+)")


class HookOutput(TypedDict):
    hookEventName: str
    additionalContext: str


def claude_project_key(project: Path) -> str:
    """Claude names a project's directory by replacing non-alphanumerics with '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(project))


def git_root(cwd: Path) -> Path | None:
    result = subprocess.run(
        ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return Path(result.stdout.strip())


def instruction_files(root: Path, cwd: Path, home: Path) -> list[Path]:
    files = [home / ".claude" / "AGENTS.md"]
    directories = [root]
    if cwd != root and root in cwd.parents:
        relative = cwd.relative_to(root)
        for index in range(1, len(relative.parts) + 1):
            directories.append(root.joinpath(*relative.parts[:index]))
    for directory in directories:
        for name in ("AGENTS.md", "CLAUDE.md"):
            candidate = directory / name
            if candidate.is_file():
                files.append(candidate)
                break
    return [path for path in files if path.is_file()]


def resolve_import(target: str, base: Path, home: Path) -> Path:
    if target.startswith("~/"):
        return home / target[2:]
    path = Path(target)
    return path if path.is_absolute() else base / path


def expand_imports(
    source: Path, home: Path, seen: set[Path], depth: int, sections: list[str]
) -> None:
    if depth > MAX_IMPORT_DEPTH:
        return
    for line in source.read_text().splitlines():
        match = IMPORT_LINE.match(line)
        if match is None:
            continue
        target = resolve_import(match.group(1), source.parent, home).resolve()
        if target in seen or not target.is_file():
            continue
        seen.add(target)
        sections.append(f"## Imported by {source}: {target}\n\n{target.read_text().rstrip()}")
        expand_imports(target, home, seen, depth + 1, sections)


def memory_section(root: Path, cwd: Path, home: Path) -> str | None:
    for project in dict.fromkeys((cwd, root)):
        memory = home / ".claude" / "projects" / claude_project_key(project) / "memory"
        index = memory / "MEMORY.md"
        if index.is_file():
            return (
                f"## Claude Code auto-memory index ({memory})\n\n"
                f"Links are relative to {memory}; read a topic file when it is relevant.\n\n"
                f"{index.read_text().rstrip()}"
            )
    return None


def build_context(cwd: Path, root: Path, home: Path) -> str:
    sections: list[str] = []
    seen: set[Path] = set()
    for source in instruction_files(root, cwd, home):
        seen.add(source.resolve())
    for source in instruction_files(root, cwd, home):
        expand_imports(source, home, seen, 1, sections)
    memory = memory_section(root, cwd, home)
    if memory is not None:
        sections.append(memory)
    if not sections:
        return ""
    header = (
        "# Context Claude Code loads automatically\n\n"
        "Codex does not expand Claude's `@path` imports or read its auto-memory, "
        "so this hook supplies them."
    )
    return "\n\n".join([header, *sections]) + "\n"


def session_cwd(raw: str) -> Path:
    if raw.strip():
        payload: object = json.loads(raw)
        if isinstance(payload, dict):
            value = cast(dict[str, object], payload).get("cwd")
            if isinstance(value, str):
                return Path(value)
    return Path.cwd()


def main(stdin: TextIO, stdout: TextIO, home: Path) -> None:
    cwd = session_cwd(stdin.read()).resolve()
    root = git_root(cwd) or cwd
    context = build_context(cwd, root.resolve(), home)
    if not context:
        return
    output: HookOutput = {"hookEventName": "SessionStart", "additionalContext": context}
    stdout.write(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main(sys.stdin, sys.stdout, Path.home())
