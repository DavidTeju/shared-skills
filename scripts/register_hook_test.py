# pyright: strict
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("register_hook.py")


def run(settings: Path, *args: str) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), str(settings), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def handlers(settings: Path, event: str) -> list[dict[str, object]]:
    data = json.loads(settings.read_text())
    return [h for group in data["hooks"][event] for h in group["hooks"]]


class RegisterHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.scratch = tempfile.TemporaryDirectory(prefix="register-hook-")
        self.settings = Path(self.scratch.name) / "hooks.json"

    def tearDown(self) -> None:
        self.scratch.cleanup()

    def test_registers_a_command_once(self) -> None:
        run(self.settings, "SessionStart", "/bin/hook")
        run(self.settings, "SessionStart", "/bin/hook")

        self.assertEqual(
            handlers(self.settings, "SessionStart"),
            [{"type": "command", "command": "/bin/hook"}],
        )

    def test_sets_extra_handler_fields_from_json_values(self) -> None:
        run(
            self.settings,
            "SessionStart",
            "/bin/hook",
            "",
            "--set",
            "additionalContextLimit=65536",
        )

        self.assertEqual(
            handlers(self.settings, "SessionStart"),
            [
                {
                    "type": "command",
                    "command": "/bin/hook",
                    "additionalContextLimit": 65536,
                }
            ],
        )

    def test_updates_fields_on_an_already_registered_handler(self) -> None:
        run(self.settings, "SessionStart", "/bin/hook")
        run(self.settings, "SessionStart", "/bin/hook", "", "--set", "timeout=10")

        self.assertEqual(
            handlers(self.settings, "SessionStart"),
            [{"type": "command", "command": "/bin/hook", "timeout": 10}],
        )

    def test_keeps_other_hooks_untouched(self) -> None:
        self.settings.write_text(
            json.dumps(
                {
                    "hooks": {
                        "SessionStart": [
                            {
                                "matcher": "",
                                "hooks": [
                                    {"type": "command", "command": "/bin/other", "timeout": 10}
                                ],
                            }
                        ]
                    }
                }
            )
        )

        run(self.settings, "SessionStart", "/bin/hook", "", "--set", "timeout=5")

        self.assertEqual(
            handlers(self.settings, "SessionStart"),
            [
                {"type": "command", "command": "/bin/other", "timeout": 10},
                {"type": "command", "command": "/bin/hook", "timeout": 5},
            ],
        )


if __name__ == "__main__":
    unittest.main()
