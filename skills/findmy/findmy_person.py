#!/usr/bin/env python3
"""Locate one Find My person without foregrounding Find My."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from typing import Any


DISTANCE_RE = re.compile(
    r"^(?:\d{1,3}(?:,\d{3})*|\d+)(?:\.\d+)?\s*(?:mi|km|ft|yd|m)$",
    re.IGNORECASE,
)
STATUS_RE = re.compile(
    r"^(?:Now|Paused|Online|Offline|No location found|"
    r"\d+\s+(?:min\.?|mins\.?|hr\.?|hrs\.?|hour(?:s)?|"
    r"day(?:s)?|week(?:s)?)\s+ago)$",
    re.IGNORECASE,
)
LOCATION_STATUS_RE = re.compile(
    r"^(.*?),\s*("
    + STATUS_RE.pattern.removeprefix("^").removesuffix("$")
    + r")$",
    re.IGNORECASE,
)


class FindMyError(RuntimeError):
    pass


@dataclass(frozen=True)
class FindMyRow:
    name: str
    location: str = ""
    staleness: str = ""
    distance: str = ""


class AppleScriptRunner:
    TABLE_PATH = [0, 0, 0, 0, 0, 3, 0, 0, 2, 0]
    TAB_PATH = [0, 0, 0, 0, 0, 3, 1]

    def _run(
        self, script: str, *, language: str = "AppleScript", timeout: int = 30
    ) -> str:
        try:
            process = subprocess.run(
                ["osascript", "-l", language, "-e", script],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as error:
            raise FindMyError("Find My accessibility request timed out") from error
        if process.returncode != 0:
            raise FindMyError("Find My accessibility request failed")
        return process.stdout.rstrip("\n")

    def ensure_open(self) -> None:
        try:
            if self._window_ready():
                return
        except FindMyError:
            pass
        process = subprocess.run(
            ["open", "-g", "-a", "FindMy"],
            capture_output=True,
            text=True,
        )
        if process.returncode != 0:
            raise FindMyError("could not open Find My")
        for _ in range(30):
            if self._window_ready():
                return
            time.sleep(0.2)
        raise FindMyError("Find My window did not become available")

    def _window_ready(self) -> bool:
        return (
            self._run(
                'tell application "System Events" to '
                'tell process "FindMy" to return (count of windows) > 0'
            )
            == "true"
        )

    def select_people(self) -> None:
        if self._people_selected():
            return
        path = json.dumps(self.TAB_PATH)
        self._run(
            f"""
const se = Application("System Events");
let element = se.processes.byName("FindMy").windows[0];
for (const index of {path}) element = element.uiElements()[index];
const people = element.radioButtons().find(
  button => button.description() === "People"
);
if (!people) throw new Error("People tab missing");
people.actions.byName("AXPress").perform();
true;
""",
            language="JavaScript",
        )
        time.sleep(0.2)
        if not self._people_selected():
            raise FindMyError("Find My People tab did not become selected")

    def _people_selected(self) -> bool:
        path = json.dumps(self.TAB_PATH)
        return (
            self._run(
                f"""
const se = Application("System Events");
let element = se.processes.byName("FindMy").windows[0];
for (const index of {path}) element = element.uiElements()[index];
const people = element.radioButtons().find(
  button => button.description() === "People"
);
if (!people) throw new Error("People tab missing");
people.value() === 1;
""",
                language="JavaScript",
            )
            == "true"
        )

    def read_rows(self) -> list[FindMyRow]:
        path = json.dumps(self.TABLE_PATH)
        raw = self._run(
            f"""
const se = Application("System Events");
let element = se.processes.byName("FindMy").windows[0];
for (const index of {path}) element = element.uiElements()[index];
function attribute(target, name) {{
  try {{ return target.attributes.byName(name).value(); }}
  catch (_) {{ return null; }}
}}
if (attribute(element, "AXIdentifier") !== "FindMyListEntries") {{
  throw new Error("Find My layout changed");
}}
const table = element.uiElements()[1];
if (table.roleDescription() !== "table") {{
  throw new Error("Find My table missing");
}}
const rows = [];
for (const row of table.uiElements()) {{
  if (attribute(row, "AXIdentifier") !== "HomeElementCell") continue;
  const fields = row.staticTexts().map(text => text.description());
  if (fields.length >= 2) rows.push(fields);
}}
JSON.stringify(rows);
""",
            language="JavaScript",
        )
        rows: list[FindMyRow] = []
        try:
            records = json.loads(raw)
        except json.JSONDecodeError as error:
            raise FindMyError("Find My returned invalid row data") from error
        for record in records:
            fields = clean_fields(record)
            if len(fields) < 2:
                continue
            row = parse_row_fields(fields)
            if row is not None:
                rows.append(row)
        if not rows:
            raise FindMyError("Find My People list returned no readable rows")
        return rows

    def scroll_up(self) -> bool:
        return self._scroll("AXScrollUpByPage")

    def scroll_down(self) -> bool:
        return self._scroll("AXScrollDownByPage")

    def _scroll(self, action: str) -> bool:
        path = json.dumps(self.TABLE_PATH)
        result = self._run(
            f"""
const se = Application("System Events");
let element = se.processes.byName("FindMy").windows[0];
for (const index of {path}) element = element.uiElements()[index];
function attribute(target, name) {{
  try {{ return target.attributes.byName(name).value(); }}
  catch (_) {{ return null; }}
}}
if (attribute(element, "AXIdentifier") !== "FindMyListEntries") {{
  throw new Error("Find My layout changed");
}}
const table = element.uiElements()[1];
const row = table.uiElements().find(
  candidate => attribute(candidate, "AXIdentifier") === "HomeElementCell"
);
if (!row) false;
else {{
  row.actions.byName("{action}").perform();
  true;
}}
""",
            language="JavaScript",
        )
        if result == "true":
            time.sleep(0.15)
            return True
        return False

    def close(self) -> None:
        pass


def parse_row_fields(fields: list[str]) -> FindMyRow | None:
    values = clean_fields(fields)
    if len(values) < 2:
        return None

    name = values.pop().strip()
    if not name:
        return None

    distance = ""
    for index, value in enumerate(values):
        if DISTANCE_RE.fullmatch(value):
            distance = values.pop(index)
            break

    locations: list[str] = []
    staleness = ""
    for value in values:
        status_match = LOCATION_STATUS_RE.fullmatch(value)
        if status_match:
            locations.append(status_match.group(1).strip())
            staleness = status_match.group(2).strip()
        elif STATUS_RE.fullmatch(value):
            if value.casefold() == "no location found":
                locations.append(value)
            else:
                staleness = value
        else:
            prefix, separator, suffix = value.rpartition(",")
            if separator and prefix.count(",") >= 1:
                locations.append(prefix.strip())
                staleness = suffix.strip()
            elif not locations:
                locations.append(value)
            elif not staleness:
                staleness = value
            else:
                raise FindMyError("Find My row metadata was ambiguous")
    if len(locations) > 1:
        raise FindMyError("Find My row metadata was ambiguous")

    return FindMyRow(
        name=name,
        location=locations[0] if locations else "",
        staleness=staleness,
        distance=distance,
    )


def clean_fields(fields: list[Any]) -> list[str]:
    return [
        str(field).strip()
        for field in fields
        if field is not None and str(field).strip()
    ]


def page_signature(rows: list[FindMyRow]) -> tuple[str, ...]:
    return tuple(row.name for row in rows)


def find_person(
    name: str,
    *,
    runner: Any | None = None,
    max_pages: int = 50,
) -> FindMyRow:
    target = name.casefold().strip()
    if not target:
        raise FindMyError("person name is required")

    owns_runner = runner is None
    client = runner or AppleScriptRunner()
    try:
        client.ensure_open()
        client.select_people()

        current_rows = client.read_rows()
        exact_candidate: FindMyRow | None = None
        partial_matches: dict[str, FindMyRow] = {}
        for direction, scroll in (
            ("end", client.scroll_down),
            ("start", client.scroll_up),
        ):
            seen: set[tuple[str, ...]] = set()
            for _ in range(max_pages):
                signature = page_signature(current_rows)
                if signature in seen:
                    break
                seen.add(signature)

                page_matches = [
                    row for row in current_rows if row.name.casefold() == target
                ]
                if len(page_matches) > 1:
                    raise FindMyError("ambiguous person name")
                if page_matches:
                    exact_candidate = page_matches[0]
                for row in current_rows:
                    candidate = row.name.casefold()
                    if candidate == target:
                        continue
                    if len(target) >= 3 and candidate.startswith(target):
                        partial_matches[candidate] = row

                if not scroll():
                    break
                next_rows = client.read_rows()
                if page_signature(next_rows) == signature:
                    current_rows = next_rows
                    break
                current_rows = next_rows
            else:
                raise FindMyError(
                    f"Find My page limit reached before list {direction}"
                )

        if exact_candidate is not None:
            return exact_candidate
        if len(partial_matches) == 1:
            return next(iter(partial_matches.values()))
        if len(partial_matches) > 1:
            raise FindMyError("ambiguous person name")
        raise FindMyError(f'no person matching "{name}" in Find My')
    finally:
        if owns_runner:
            client.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Locate one Find My person without foregrounding Find My."
    )
    parser.add_argument("name")
    args = parser.parse_args()
    try:
        print(
            json.dumps(
                asdict(find_person(args.name)),
                ensure_ascii=False,
                indent=2,
            )
        )
    except FindMyError as error:
        print(f"findmy-person: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
