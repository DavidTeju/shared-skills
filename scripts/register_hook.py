#!/usr/bin/env python3
# pyright: strict
"""Register a hook command in a Claude Code settings.json or Codex hooks.json file.

Usage: register_hook.py <settings_file> <event_type> <hook_command> [matcher]
                        [--set key=value ...]

`matcher` defaults to "" (every tool). Idempotent: adds no duplicates and leaves
the file untouched when nothing changes. `--set` writes extra handler fields
(e.g. `additionalContextLimit=65536`) on the new or already-registered handler;
each value is parsed as JSON, else kept as a string. Creates the file if it
doesn't exist; refuses to overwrite malformed JSON.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import cast

JsonObject = dict[str, object]


def parse_field(assignment: str) -> tuple[str, object]:
    key, separator, raw = assignment.partition("=")
    if not separator or not key:
        raise argparse.ArgumentTypeError(f"expected key=value, got {assignment!r}")
    try:
        value: object = json.loads(raw)
    except json.JSONDecodeError:
        value = raw
    return key, value


def load_settings(path: Path) -> JsonObject:
    if not path.exists() or not path.read_text().strip():
        return {}
    loaded: object = json.loads(path.read_text())
    if not isinstance(loaded, dict):
        raise SystemExit(f"{path}: top level is not a JSON object")
    return cast(JsonObject, loaded)


def find_handler(groups: list[JsonObject], command: str) -> JsonObject | None:
    for group in groups:
        for handler in cast(list[JsonObject], group.get("hooks", [])):
            if handler.get("command") == command:
                return handler
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Register a hook command.")
    parser.add_argument("settings_file", type=Path)
    parser.add_argument("event_type")
    parser.add_argument("hook_command")
    parser.add_argument("matcher", nargs="?", default="")
    parser.add_argument("--set", dest="fields", type=parse_field, action="append", default=[])
    args = parser.parse_args()
    settings_file = cast(Path, args.settings_file)
    event_type = cast(str, args.event_type)
    hook_command = cast(str, args.hook_command)
    matcher = cast(str, args.matcher)
    fields = cast(list[tuple[str, object]], args.fields)

    settings = load_settings(settings_file)
    before = json.dumps(settings)
    hooks = cast(JsonObject, settings.setdefault("hooks", {}))
    groups = cast(list[JsonObject], hooks.setdefault(event_type, []))

    handler: JsonObject | None = find_handler(groups, hook_command)
    if handler is None:
        handler = {"type": "command", "command": hook_command}
        groups.append({"matcher": matcher, "hooks": [handler]})
    for key, value in fields:
        handler[key] = value

    if json.dumps(settings) != before or not settings_file.exists():
        settings_file.write_text(json.dumps(settings, indent=4) + "\n")


if __name__ == "__main__":
    try:
        main()
    except json.JSONDecodeError as error:
        print(f"refusing to overwrite malformed JSON: {error}", file=sys.stderr)
        sys.exit(1)
