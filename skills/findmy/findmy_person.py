#!/usr/bin/env python3
"""Locate one Find My person without foregrounding Find My."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable


DISTANCE_RE = re.compile(
    r",\s*((?:\d{1,3}(?:,\d{3})*|\d+)(?:\.\d+)?\s*(?:mi|km|ft|yd|m))\s*$",
    re.IGNORECASE,
)
STALENESS_RE = re.compile(
    r"(?:^|,\s*)((?:Now|Paused|Online|Offline)|"
    r"(?:\d+\s+(?:min\.?|mins\.?|hr\.?|hrs\.?|hour(?:s)?|day(?:s)?|week(?:s)?)\s+ago))\s*$",
    re.IGNORECASE,
)


class FindMyError(RuntimeError):
    def __init__(self, message: str, *, code: str = "") -> None:
        super().__init__(message)
        self.code = code


class PeekabooRunner:
    EXPECTED_VERSION = "Peekaboo 4.2.2 "
    EXPECTED_SHA256 = (
        "795176aaf84396b24e9e3ad10863ac0f"
        "8858e09695e3965e2b80b38c67701d8a"
    )
    EXPECTED_PATH = Path(
        "/opt/homebrew/lib/node_modules/@steipete/peekaboo/peekaboo"
    )
    SUPPORT_DIR = (
        Path.home() / "Library/Application Support/Peekaboo"
    )

    def __init__(self, binary: str | None = None) -> None:
        self.binary = binary or shutil.which("peekaboo")
        if not self.binary:
            raise FindMyError("peekaboo is not installed or not on PATH")
        resolved = Path(self.binary).resolve()
        if resolved != self.EXPECTED_PATH:
            raise FindMyError("unexpected peekaboo installation path")
        digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
        if digest != self.EXPECTED_SHA256:
            raise FindMyError("peekaboo binary checksum mismatch")
        version = subprocess.run(
            [self.binary, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if (
            version.returncode != 0
            or not version.stdout.startswith(self.EXPECTED_VERSION)
        ):
            raise FindMyError("unexpected peekaboo version")

        self._stop_idle_daemons()
        self.snapshots: set[str] = set()
        self.socket: str | None = None

    def _stop_idle_daemons(self) -> None:
        sockets = [self.SUPPORT_DIR / "daemon.sock"]
        for metadata_path in self.SUPPORT_DIR.glob(
            "daemon-*.sock.managed-auto.json"
        ):
            socket = _managed_socket(metadata_path)
            if socket:
                sockets.append(Path(socket))
        for socket in dict.fromkeys(sockets):
            if not socket.exists():
                continue
            status = subprocess.run(
                [
                    self.binary,
                    "daemon",
                    "status",
                    "--bridge-socket",
                    str(socket),
                    "--json",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if status.returncode != 0:
                continue
            try:
                data = (json.loads(status.stdout).get("data") or {})
            except json.JSONDecodeError:
                continue
            active = int((data.get("activity") or {}).get("activeRequests", 0))
            if active:
                raise FindMyError("peekaboo is busy with another task")
            subprocess.run(
                [
                    self.binary,
                    "daemon",
                    "stop",
                    "--bridge-socket",
                    str(socket),
                    "--json",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
        time.sleep(0.5)

    def run(self, args: list[str]) -> dict[str, Any]:
        command = [self.binary, *args]
        if self.socket:
            command.extend(["--bridge-socket", self.socket])
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if process.returncode != 0:
            command_name = " ".join(args[:3])
            code = ""
            try:
                failed = json.loads(process.stdout)
                code = str((failed.get("error") or {}).get("code") or "")
            except json.JSONDecodeError:
                pass
            raise FindMyError(
                f"peekaboo {command_name} failed"
                + (f" ({code})" if code else ""),
                code=code,
            )
        try:
            result = json.loads(process.stdout)
        except json.JSONDecodeError as error:
            raise FindMyError("peekaboo returned invalid JSON") from error
        if not result.get("success"):
            error = result.get("error") or {}
            raise FindMyError(
                f"peekaboo {' '.join(args[:3])} failed"
                + (f" ({error.get('code')})" if error.get("code") else ""),
                code=str(error.get("code") or ""),
            )
        snapshot_id = (result.get("data") or {}).get("snapshot_id")
        if snapshot_id:
            self.snapshots.add(str(snapshot_id))
        return result

    def prepare_capture_owner(self) -> None:
        with tempfile.TemporaryDirectory(
            prefix="findmy-peekaboo-bootstrap-"
        ) as scratch:
            process = subprocess.run(
                [
                    self.binary,
                    "see",
                    "--app",
                    "Find My",
                    "--window-title",
                    "Find My",
                    "--mode",
                    "window",
                    "--capture-engine",
                    "sckit",
                    "--no-elements",
                    "--path",
                    str(Path(scratch) / "bootstrap.png"),
                    "--json",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if process.returncode != 0:
                self._stop_idle_daemons()
                raise FindMyError(
                    "Find My has not rendered; open its window once and leave it open"
                )
            try:
                result = json.loads(process.stdout)
            except json.JSONDecodeError as error:
                raise FindMyError(
                    "peekaboo capture bootstrap returned invalid JSON"
                ) from error
            snapshot_id = (result.get("data") or {}).get("snapshot_id")
            if snapshot_id:
                self.snapshots.add(str(snapshot_id))

        candidates = sorted(
            self.SUPPORT_DIR.glob("daemon-*.sock.managed-auto.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for metadata_path in candidates:
            socket = _managed_socket(metadata_path)
            if socket:
                self.socket = socket
                return
        self._stop_idle_daemons()
        raise FindMyError("peekaboo capture owner socket was not found")

    def close(self) -> None:
        for snapshot_id in getattr(self, "snapshots", set()):
            try:
                subprocess.run(
                    [
                        self.binary,
                        "clean",
                        "--snapshot",
                        snapshot_id,
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            except subprocess.TimeoutExpired:
                pass
        self.snapshots = set()
        if self.socket:
            try:
                subprocess.run(
                    [
                        self.binary,
                        "daemon",
                        "stop",
                        "--bridge-socket",
                        self.socket,
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            except subprocess.TimeoutExpired:
                pass
        self.socket = None

    def ensure_findmy_open(self) -> None:
        process = subprocess.run(
            ["open", "-g", "-a", "FindMy"],
            capture_output=True,
            text=True,
        )
        if process.returncode != 0:
            raise FindMyError(
                f"could not open Find My: {process.stderr.strip()}"
            )


def parse_row_label(
    label: str, *, known_name: str | None = None
) -> dict[str, str]:
    text = " ".join(label.split())
    if known_name is not None:
        prefix = known_name.casefold() + ","
        if not text.casefold().startswith(prefix):
            raise FindMyError("unexpected Find My row format")
        name = text[: len(known_name)]
        text = text[len(known_name) :].lstrip(" ,")
    else:
        if "," not in text:
            raise FindMyError("unexpected Find My row format")
        name, text = text.split(",", 1)
        text = text.strip()

    distance = ""
    distance_match = DISTANCE_RE.search(text)
    if distance_match:
        distance = distance_match.group(1)
        text = text[: distance_match.start()].rstrip()

    staleness = ""
    staleness_match = STALENESS_RE.search(text)
    if staleness_match:
        staleness = staleness_match.group(1)
        text = text[: staleness_match.start()].rstrip()

    return {
        "name": name.strip(),
        "location": text.strip(" ,"),
        "staleness": staleness,
        "distance": distance,
    }


def exact_display_name(label: str, target: str) -> str | None:
    for index, character in enumerate(label):
        if character != ",":
            continue
        candidate = label[:index].strip()
        if candidate.casefold() == target:
            return candidate
    return None


def _managed_socket(metadata_path: Path) -> str | None:
    try:
        metadata = json.loads(metadata_path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    socket = metadata.get("socketPath")
    if not isinstance(socket, str) or not Path(socket).exists():
        return None
    return socket


def walk(value: Any):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def visible_state(
    data: dict[str, Any],
) -> tuple[str, str, str, bool, list[str]]:
    snapshot_id = data.get("snapshot_id")
    if not snapshot_id:
        raise FindMyError("Peekaboo capture did not return a snapshot ID")

    table_id = ""
    people_id = ""
    people_selected = False
    labels: list[str] = []
    for node in walk(data):
        if node.get("role") == "group" and node.get("label") == "table":
            table_id = node.get("id") or table_id
        if node.get("label") == "People" and node.get("role") == "checkbox":
            people_id = node.get("id") or people_id
            people_selected = bool(node.get("is_selected"))
        if (
            node.get("identifier") == "HomeElementCell"
            and node.get("label") not in (None, "group")
        ):
            labels.append(str(node["label"]))

    if not table_id or not people_id:
        raise FindMyError("Find My People tab or table was not exposed by Accessibility")
    return snapshot_id, table_id, people_id, people_selected, labels


def choose_window(result: dict[str, Any]) -> int:
    windows = (result.get("data") or {}).get("windows") or []
    candidates = [
        window
        for window in windows
        if window.get("window_title") == "Find My"
        and window.get("bounds", {}).get("height", 0) > 100
    ]
    if not candidates:
        raise FindMyError("no Find My window is available")
    candidates.sort(key=lambda window: not bool(window.get("is_on_screen")))
    return int(candidates[0]["window_id"])


def wait_for_window(
    client: Any,
    *,
    sleep: Callable[[float], None],
    attempts: int = 12,
) -> int:
    for attempt in range(attempts):
        result = client.run(
            ["window", "list", "--app", "Find My", "--json"]
        )
        try:
            return choose_window(result)
        except FindMyError:
            if attempt == attempts - 1:
                raise
            sleep(0.5)
    raise FindMyError("no Find My window is available")


def _find_person_with_client(
    name: str,
    *,
    client: Any,
    sleep: Callable[[float], None] = time.sleep,
    max_pages: int = 30,
) -> dict[str, str]:
    target = name.casefold().strip()
    if not target:
        raise FindMyError("person name is required")

    ensure_open = getattr(client, "ensure_findmy_open", None)
    if ensure_open is not None:
        ensure_open()
    prepare_capture_owner = getattr(client, "prepare_capture_owner", None)
    if prepare_capture_owner is not None:
        prepare_capture_owner()
    window_id = wait_for_window(client, sleep=sleep)

    with tempfile.TemporaryDirectory(prefix="findmy-person-") as scratch:
        capture_index = 0

        def capture():
            nonlocal capture_index
            path = str(Path(scratch) / f"page-{capture_index}.png")
            capture_index += 1
            args = [
                "see",
                "--window-id",
                str(window_id),
                "--mode",
                "window",
                "--capture-engine",
                "sckit",
                "--path",
                path,
                "--json",
            ]
            for attempt in range(12):
                try:
                    result = client.run(args)
                    return visible_state(result.get("data") or {})
                except FindMyError:
                    if attempt == 11:
                        raise
                    sleep(0.5)
            raise FindMyError("Find My window did not become capturable")

        snapshot, table_id, people_id, people_selected, _ = capture()
        if not people_selected:
            client.run(
                [
                    "click",
                    "--on",
                    people_id,
                    "--snapshot",
                    snapshot,
                    "--window-id",
                    str(window_id),
                    "--json",
                ]
            )
            sleep(0.5)
            snapshot, table_id, _, people_selected, _ = capture()
            if not people_selected:
                raise FindMyError("Find My People tab did not become selected")

        client.run(
            [
                "scroll",
                "--direction",
                "up",
                "--amount",
                "100",
                "--on",
                table_id,
                "--snapshot",
                snapshot,
                "--window-id",
                str(window_id),
                "--json",
            ]
        )
        sleep(0.5)

        seen_pages: set[tuple[str, ...]] = set()
        exact_matches: dict[str, tuple[str, str]] = {}
        partial_matches: dict[str, tuple[str, str]] = {}
        exhausted = False
        uncertain_scroll = False
        retried_same_page = False
        try:
            for _ in range(max_pages):
                snapshot, table_id, _, people_selected, labels = capture()
                if not people_selected:
                    raise FindMyError("Find My People tab is not selected")
                signature = tuple(labels)
                if signature in seen_pages:
                    if uncertain_scroll and not retried_same_page:
                        retried_same_page = True
                        try:
                            client.run(
                                [
                                    "scroll",
                                    "--direction",
                                    "down",
                                    "--amount",
                                    "1",
                                    "--on",
                                    table_id,
                                    "--snapshot",
                                    snapshot,
                                    "--window-id",
                                    str(window_id),
                                    "--json",
                                ]
                            )
                            uncertain_scroll = False
                        except FindMyError as error:
                            if error.code != "INTERACTION_FAILED":
                                raise
                            uncertain_scroll = True
                        sleep(0.5)
                        continue
                    exhausted = True
                    break
                seen_pages.add(signature)
                uncertain_scroll = False
                retried_same_page = False

                for label in labels:
                    exact_name = exact_display_name(label, target)
                    if exact_name is not None:
                        exact_matches[label] = (label, exact_name)
                        continue
                    display_name = label.split(",", 1)[0].strip()
                    candidate = display_name.casefold()
                    if len(target) >= 3 and candidate.startswith(target):
                        partial_matches[label] = (label, display_name)

                try:
                    client.run(
                        [
                            "scroll",
                            "--direction",
                            "down",
                            "--amount",
                            "1",
                            "--on",
                            table_id,
                            "--snapshot",
                            snapshot,
                            "--window-id",
                            str(window_id),
                            "--json",
                        ]
                    )
                except FindMyError as error:
                    if error.code != "INTERACTION_FAILED":
                        raise
                    uncertain_scroll = True
                sleep(0.5)
        finally:
            try:
                snapshot, table_id, _, _, _ = capture()
                client.run(
                    [
                        "scroll",
                        "--direction",
                        "up",
                        "--amount",
                        "100",
                        "--on",
                        table_id,
                        "--snapshot",
                        snapshot,
                        "--window-id",
                        str(window_id),
                        "--json",
                    ]
                )
            except FindMyError:
                pass

        if not exhausted:
            raise FindMyError("Find My page limit reached before list end")
        if len(exact_matches) == 1:
            label, display_name = next(iter(exact_matches.values()))
            return parse_row_label(label, known_name=display_name)
        if len(exact_matches) > 1:
            raise FindMyError("ambiguous person name")
        if len(partial_matches) == 1:
            label, display_name = next(iter(partial_matches.values()))
            return parse_row_label(label, known_name=display_name)
        if len(partial_matches) > 1:
            raise FindMyError("ambiguous person name")
        raise FindMyError(f'no person matching "{name}" in Find My')


def find_person(
    name: str,
    *,
    runner: Any | None = None,
    sleep: Callable[[float], None] = time.sleep,
    max_pages: int = 30,
) -> dict[str, str]:
    owns_runner = runner is None
    client = runner or PeekabooRunner()
    try:
        return _find_person_with_client(
            name,
            client=client,
            sleep=sleep,
            max_pages=max_pages,
        )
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
        print(json.dumps(find_person(args.name), ensure_ascii=False, indent=2))
    except FindMyError as error:
        print(f"findmy-person: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
