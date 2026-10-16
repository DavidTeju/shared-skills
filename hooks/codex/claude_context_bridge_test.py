# pyright: strict
import io
import json
import tempfile
import unittest
from pathlib import Path

import claude_context_bridge as bridge


class ProjectKeyTest(unittest.TestCase):
    def test_encodes_every_non_alphanumeric_character_as_a_dash(self) -> None:
        self.assertEqual(
            bridge.claude_project_key(
                Path("/Users/me/projects/personal_assistant_claude")
            ),
            "-Users-me-projects-personal-assistant-claude",
        )


class ContextTest(unittest.TestCase):
    def setUp(self) -> None:
        self.scratch = tempfile.TemporaryDirectory(prefix="bridge-test-")
        base = Path(self.scratch.name).resolve()
        self.home = base / "home"
        self.repo = base / "my_repo"
        (self.home / ".claude").mkdir(parents=True)
        self.repo.mkdir()

    def tearDown(self) -> None:
        self.scratch.cleanup()

    def build(self) -> str:
        return bridge.build_context(self.repo, self.repo, self.home)

    def test_expands_at_imports_in_the_project_agents_file(self) -> None:
        (self.repo / "AGENTS.md").write_text("@SOUL.md this is who you are\nbody\n")
        (self.repo / "SOUL.md").write_text("I am Ori.\n")

        context = self.build()

        self.assertIn("I am Ori.", context)
        self.assertIn(str(self.repo / "SOUL.md"), context)

    def test_expands_imports_recursively_without_looping(self) -> None:
        (self.repo / "AGENTS.md").write_text("@a.md\n")
        (self.repo / "a.md").write_text("alpha\n@b.md\n")
        (self.repo / "b.md").write_text("beta\n@a.md\n")

        context = self.build()

        self.assertEqual(context.count("alpha"), 1)
        self.assertEqual(context.count("beta"), 1)

    def test_expands_imports_in_the_global_agents_file(self) -> None:
        (self.home / ".claude" / "AGENTS.md").write_text("@~/notes/me.md\n")
        (self.home / "notes").mkdir()
        (self.home / "notes" / "me.md").write_text("global fact\n")

        self.assertIn("global fact", self.build())

    def test_ignores_at_mentions_that_are_not_files(self) -> None:
        (self.repo / "AGENTS.md").write_text("@davidteju/dev-config is shared\n")

        self.assertEqual(self.build(), "")

    def test_includes_the_claude_memory_index_and_its_directory(self) -> None:
        memory = (
            self.home
            / ".claude"
            / "projects"
            / bridge.claude_project_key(self.repo)
            / "memory"
        )
        memory.mkdir(parents=True)
        (memory / "MEMORY.md").write_text("- [Fact](fact.md) - remembered\n")

        context = self.build()

        self.assertIn("remembered", context)
        self.assertIn(str(memory), context)

    def test_returns_empty_when_there_is_nothing_codex_lacks(self) -> None:
        (self.repo / "AGENTS.md").write_text("plain instructions\n")

        self.assertEqual(self.build(), "")


class MainTest(unittest.TestCase):
    def test_emits_session_start_additional_context_json(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bridge-main-") as scratch:
            repo = Path(scratch) / "repo"
            home = Path(scratch) / "home"
            repo.mkdir()
            (home / ".claude").mkdir(parents=True)
            (repo / "AGENTS.md").write_text("@USER.md\n")
            (repo / "USER.md").write_text("Femi wears size 12.\n")
            stdout = io.StringIO()

            bridge.main(io.StringIO(json.dumps({"cwd": str(repo)})), stdout, home)

            payload = json.loads(stdout.getvalue())
            output = payload["hookSpecificOutput"]
            self.assertEqual(output["hookEventName"], "SessionStart")
            self.assertIn("Femi wears size 12.", output["additionalContext"])

    def test_prints_nothing_when_there_is_no_context(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bridge-main-") as scratch:
            stdout = io.StringIO()

            bridge.main(io.StringIO(json.dumps({"cwd": scratch})), stdout, Path(scratch))

            self.assertEqual(stdout.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
