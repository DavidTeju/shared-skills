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


@dataclass(frozen=True)
class FindMyDetails:
    """What a person's info pane adds to their row: a street address."""

    address: str = ""
    address_status: str = ""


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
            reason = process.stderr.strip() or f"osascript exited {process.returncode}"
            raise FindMyError(f"Find My accessibility request failed: {reason}")
        return process.stdout.rstrip("\n")

    def ensure_open(self) -> None:
        try:
            if self._window_ready():
                return
        except FindMyError:
            pass
        if self._window_off_screen():
            # macOS hides a window on another desktop from accessibility, and
            # opening the app again does not bring it over.
            raise FindMyError(
                "the Find My window is on another desktop (Space); "
                "it can be read only from the desktop it is on"
            )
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

    def _window_off_screen(self) -> bool:
        """Whether Find My has a main window that is on no visible desktop."""
        return (
            self._run(
                """
ObjC.import("CoreGraphics");
const everyWindow = ObjC.deepUnwrap(
  ObjC.castRefToObject($.CGWindowListCopyWindowInfo(0, 0))
);
const mine = everyWindow.filter(
  w => w.kCGWindowOwnerName === "Find My" && w.kCGWindowLayer === 0
    && w.kCGWindowBounds.Height > 100
);
mine.length > 0 && !mine.some(w => w.kCGWindowIsOnscreen);
""",
                language="JavaScript",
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
const pageAction = row && row.actions().find(
  candidate => candidate.name() === "{action}"
);
if (!pageAction) false;
else {{
  pageAction.perform();
  true;
}}
""",
            language="JavaScript",
        )
        if result == "true":
            time.sleep(0.15)
            return True
        return False

    def read_details(self, name: str) -> FindMyDetails:
        """Reads the info pane of the person shown as `name` on the visible
        page of the list: selects their row, opens More Info, reads it and
        closes it again. It presses nothing else in the pane."""
        path = json.dumps(self.TABLE_PATH)
        raw = self._run(
            f"""
const se = Application("System Events");
const win = se.processes.byName("FindMy").windows[0];
const wanted = {json.dumps(name)};
function attribute(target, name) {{
  try {{ return target.attributes.byName(name).value(); }}
  catch (_) {{ return null; }}
}}
function role(target) {{ try {{ return target.role(); }} catch (_) {{ return ""; }} }}
function label(target) {{
  try {{ return target.description(); }} catch (_) {{ return ""; }}
}}
function find(parent, wants, depth) {{
  if (depth > 16) return null;
  let children;
  try {{ children = parent.uiElements(); }} catch (_) {{ return null; }}
  for (const child of children) {{
    if (attribute(child, "AXIdentifier") === "FindMyListEntries") continue;
    if (role(child) === "AXGenericElement") continue;
    if (wants(child)) return child;
    const hit = find(child, wants, depth + 1);
    if (hit) return hit;
  }}
  return null;
}}
function waitFor(look) {{
  for (let attempt = 0; attempt < 25; attempt++) {{
    const found = look();
    if (found) return found;
    delay(0.2);
  }}
  return null;
}}
const popover = () => win.uiElements().find(child => role(child) === "AXPopover");
const stale = popover();
if (stale) stale.actions.byName("AXCancel").perform();

let list = win;
for (const index of {path}) list = list.uiElements()[index];
if (attribute(list, "AXIdentifier") !== "FindMyListEntries") {{
  throw new Error("Find My layout changed");
}}
const row = list.uiElements()[1].uiElements().find(
  candidate => attribute(candidate, "AXIdentifier") === "HomeElementCell"
    && candidate.staticTexts().some(text => text.description() === wanted)
);
if (!row) throw new Error("person is not on the visible page");
row.staticTexts().find(text => text.description() === wanted)
  .actions.byName("AXPress").perform();

const more = waitFor(() => attribute(row, "AXSelected") === true && find(
  win, child => role(child) === "AXButton" && label(child) === "More Info", 0
));
if (!more) throw new Error("More Info button missing");
more.actions.byName("AXPress").perform();
const pane = waitFor(popover);
if (!pane) throw new Error("info pane did not open");

const read = identifier => {{
  const found = find(
    pane, child => attribute(child, "AXIdentifier") === identifier, 0
  );
  return found ? label(found) : null;
}};
const result = {{
  primary: read("PrimaryLabel"),
  secondary: read("SecondaryLabel"),
  tertiary: read("TertiaryLabel"),
}};
pane.actions.byName("AXCancel").perform();
result.closed = !!waitFor(() => !popover());
JSON.stringify(result);
""",
            language="JavaScript",
            timeout=60,
        )
        try:
            record = json.loads(raw)
        except json.JSONDecodeError as error:
            raise FindMyError("Find My returned invalid info pane data") from error
        return parse_details(name, record)

    def close(self) -> None:
        pass


def parse_details(name: str, record: dict[str, Any]) -> FindMyDetails:
    """Turns what the info pane showed into details for `name`, refusing a
    pane that belongs to anyone else."""
    shown = str(record.get("primary") or "").strip()
    if shown != name:
        raise FindMyError("the Find My info pane showed someone else")
    if not record.get("closed"):
        raise FindMyError("the Find My info pane is still open")
    return FindMyDetails(
        address=str(record.get("secondary") or "").strip(),
        address_status=str(record.get("tertiary") or "").strip(),
    )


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
                    return page_matches[0]
                page_partial = {
                    row.name.casefold(): row
                    for row in current_rows
                    if len(target) >= 3
                    and row.name.casefold() != target
                    and row.name.casefold().startswith(target)
                }
                if len(page_partial) == 1:
                    return next(iter(page_partial.values()))
                if len(page_partial) > 1:
                    raise FindMyError("ambiguous person name")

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

        raise FindMyError(f'no person matching "{name}" in Find My')
    finally:
        if owns_runner:
            client.close()


def person_details(
    name: str,
    *,
    runner: Any | None = None,
    max_pages: int = 50,
) -> tuple[FindMyRow, FindMyDetails]:
    """Finds one person and reads their info pane as well as their row."""
    owns_runner = runner is None
    client = runner or AppleScriptRunner()
    try:
        row = find_person(name, runner=client, max_pages=max_pages)
        return row, client.read_details(row.name)
    finally:
        if owns_runner:
            client.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Locate one Find My person without foregrounding Find My."
    )
    parser.add_argument("name")
    parser.add_argument(
        "--details",
        action="store_true",
        help="also read the person's info pane, for their street address",
    )
    args = parser.parse_args()
    try:
        if args.details:
            row, details = person_details(args.name)
            found = {**asdict(row), **asdict(details)}
        else:
            found = asdict(find_person(args.name))
        print(json.dumps(found, ensure_ascii=False, indent=2))
    except FindMyError as error:
        print(f"findmy-person: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
