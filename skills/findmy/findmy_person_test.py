import unittest
from unittest.mock import patch

import findmy_person


def row(name, location="", staleness="", distance=""):
    return findmy_person.FindMyRow(
        name=name,
        location=location,
        staleness=staleness,
        distance=distance,
    )


class FindPersonTest(unittest.TestCase):
    def test_page_signature_ignores_live_location_changes(self):
        before = [row("Alice", "Seattle", "Now", "1 mi")]
        after = [row("Alice", "Seattle", "1 min. ago", "1.1 mi")]

        self.assertEqual(
            findmy_person.page_signature(before),
            findmy_person.page_signature(after),
        )

    def test_returns_exact_match_without_scanning_later_pages(self):
        runner = FakeRunner(
            [[row("Amira Galan Colon", "Chicago, IL", "Now", "1,736 mi")]]
        )

        result = findmy_person.find_person(
            "Amira Galan Colon", runner=runner
        )

        self.assertEqual(result.name, "Amira Galan Colon")
        self.assertEqual(result.location, "Chicago, IL")
        self.assertEqual(result.staleness, "Now")
        self.assertEqual(runner.down_calls, 0)

    def test_paginates_until_exact_match(self):
        runner = FakeRunner(
            [
                [row("Natasha", "Seattle, WA")],
                [row("Kaleb Cole", "Seattle, WA")],
                [row("Helishibat", "Home", "8 min. ago", "2,187 mi")],
            ]
        )

        result = findmy_person.find_person("Helishibat", runner=runner)

        self.assertEqual(result.name, "Helishibat")
        self.assertEqual(result.location, "Home")
        self.assertEqual(runner.down_calls, 2)
        self.assertEqual(runner.up_calls, 0)

    def test_searches_downward_before_scanning_pages_above_start(self):
        runner = FakeRunner(
            [
                [row("Alice")],
                [row("Bob")],
                [row("Amira Galan Colon", "Chicago, IL", "Now")],
            ],
            start_index=1,
        )

        result = findmy_person.find_person(
            "Amira Galan Colon", runner=runner
        )

        self.assertEqual(result.location, "Chicago, IL")
        self.assertEqual(runner.scroll_calls[0], "down")

    def test_returns_exact_match_before_later_page_failure(self):
        runner = FakeRunner(
            [
                [row("Amira Galan Colon", "Chicago, IL", "Now", "1,736 mi")],
                [row("Someone Else")],
            ],
            fail_read_after=1,
        )

        result = findmy_person.find_person(
            "Amira Galan Colon", runner=runner
        )

        self.assertEqual(result.location, "Chicago, IL")

    def test_rejects_empty_name(self):
        with self.assertRaisesRegex(
            findmy_person.FindMyError, "person name is required"
        ):
            findmy_person.find_person(" ", runner=FakeRunner([[]]))

    def test_rejects_ambiguous_partial_name(self):
        runner = FakeRunner(
            [[row("Alex Smith"), row("Alex Jones")]]
        )

        with self.assertRaisesRegex(
            findmy_person.FindMyError, "ambiguous person name"
        ):
            findmy_person.find_person("Alex", runner=runner)

    def test_returns_single_partial_match_before_later_page_failure(self):
        runner = FakeRunner(
            [
                [row("Amira Galan Colon", "Chicago, IL", "Now")],
                [row("Someone Else")],
            ],
            fail_read_after=1,
        )

        result = findmy_person.find_person("Amira", runner=runner)

        self.assertEqual(result.name, "Amira Galan Colon")
        self.assertEqual(result.location, "Chicago, IL")

    def test_rejects_duplicate_exact_names_on_page(self):
        runner = FakeRunner(
            [[row("Alice", "Seattle"), row("Alice", "Bellevue")]]
        )

        with self.assertRaisesRegex(
            findmy_person.FindMyError, "ambiguous person name"
        ):
            findmy_person.find_person("Alice", runner=runner)

    def test_deduplicates_same_name_across_pages_when_live_fields_change(self):
        runner = FakeRunner(
            [
                [row("Alice", "Seattle", "Now", "1 mi")],
                [row("Alice", "Seattle", "1 min. ago", "1.1 mi")],
            ]
        )

        result = findmy_person.find_person("Alice", runner=runner)

        self.assertEqual(result.name, "Alice")
        self.assertEqual(result.location, "Seattle")

    def test_reports_not_found_after_reaching_bottom(self):
        runner = FakeRunner([[row("Alice")], [row("Bob")]])

        with self.assertRaisesRegex(
            findmy_person.FindMyError, 'no person matching "Carol"'
        ):
            findmy_person.find_person("Carol", runner=runner)

    def test_reports_page_limit_separately(self):
        runner = FakeRunner(
            [[row("Alice")], [row("Bob")], [row("Carol")]]
        )

        with self.assertRaisesRegex(
            findmy_person.FindMyError, "page limit"
        ):
            findmy_person.find_person(
                "Helishibat", runner=runner, max_pages=1
            )


class PersonDetailsTest(unittest.TestCase):
    def test_reads_the_info_pane_of_the_person_found(self):
        runner = FakeRunner(
            [[row("Alice Example", "Seattle, WA", "Now", "681 mi")]],
            details={
                "Alice Example": {
                    "primary": "Alice Example",
                    "secondary": "1 Main St, Seattle, WA  98101",
                    "tertiary": "Live",
                    "closed": True,
                }
            },
        )

        person, details = findmy_person.person_details("alice", runner=runner)

        self.assertEqual(person.name, "Alice Example")
        self.assertEqual(details.address, "1 Main St, Seattle, WA  98101")
        self.assertEqual(details.address_status, "Live")
        # The pane is opened by the name Find My shows, not by what was typed.
        self.assertEqual(runner.details_calls, ["Alice Example"])

    def test_refuses_a_pane_that_shows_someone_else(self):
        with self.assertRaisesRegex(
            findmy_person.FindMyError, "someone else"
        ):
            findmy_person.parse_details(
                "Alice Example",
                {
                    "primary": "Bob Example",
                    "secondary": "2 Side St",
                    "tertiary": "Live",
                    "closed": True,
                },
            )

    def test_reports_a_pane_it_could_not_close(self):
        with self.assertRaisesRegex(findmy_person.FindMyError, "still open"):
            findmy_person.parse_details(
                "Alice Example",
                {
                    "primary": "Alice Example",
                    "secondary": "1 Main St",
                    "tertiary": "Live",
                    "closed": False,
                },
            )

    def test_keeps_an_empty_address_when_find_my_has_none(self):
        details = findmy_person.parse_details(
            "Alice Example",
            {
                "primary": "Alice Example",
                "secondary": None,
                "tertiary": "No location found",
                "closed": True,
            },
        )

        self.assertEqual(details.address, "")
        self.assertEqual(details.address_status, "No location found")

    def test_does_not_open_the_pane_for_a_person_it_cannot_find(self):
        runner = FakeRunner([[row("Alice Example")]], details={})

        with self.assertRaises(findmy_person.FindMyError):
            findmy_person.person_details("Zed", runner=runner)

        self.assertEqual(runner.details_calls, [])


class AppleScriptRunnerTest(unittest.TestCase):
    def test_a_failed_request_says_what_macos_said(self):
        runner = findmy_person.AppleScriptRunner()
        failed = findmy_person.subprocess.CompletedProcess(
            ["osascript"], 1, "", "execution error: Invalid index. (-1719)\n"
        )
        with patch("findmy_person.subprocess.run", return_value=failed):
            with self.assertRaisesRegex(
                findmy_person.FindMyError, r"Invalid index\. \(-1719\)"
            ):
                runner.select_people()

    def test_says_when_the_window_is_on_another_desktop_instead_of_opening(self):
        runner = findmy_person.AppleScriptRunner()
        with (
            patch.object(runner, "_window_ready", return_value=False),
            patch.object(runner, "_window_off_screen", return_value=True),
            patch("findmy_person.subprocess.run") as run,
        ):
            with self.assertRaisesRegex(
                findmy_person.FindMyError, "another desktop"
            ):
                runner.ensure_open()

        run.assert_not_called()

    def test_ensure_open_does_not_launch_when_window_exists(self):
        runner = findmy_person.AppleScriptRunner()
        with (
            patch.object(runner, "_run", return_value="true"),
            patch("findmy_person.subprocess.run") as run,
        ):
            runner.ensure_open()

        run.assert_not_called()

    def test_scroll_treats_missing_page_action_as_list_boundary(self):
        runner = findmy_person.AppleScriptRunner()

        def run(script, **_kwargs):
            if "row.actions().find(" not in script:
                raise findmy_person.FindMyError(
                    "Can't get object. (-1728)"
                )
            return "false"

        with patch.object(runner, "_run", side_effect=run):
            self.assertFalse(runner.scroll_down())


class ParseRowFieldsTest(unittest.TestCase):
    def test_parses_separate_staleness_field(self):
        self.assertEqual(
            findmy_person.parse_row_fields(
                ["Chicago, IL", "5 min. ago", "1,736 mi", "Amira"]
            ),
            row("Amira", "Chicago, IL", "5 min. ago", "1,736 mi"),
        )

    def test_parses_staleness_without_space_before_separator(self):
        self.assertEqual(
            findmy_person.parse_row_fields(
                ["Chicago, IL, 5 min. ago", "1,736 mi", "Amira"]
            ),
            row("Amira", "Chicago, IL", "5 min. ago", "1,736 mi"),
        )

    def test_filters_null_accessibility_fields(self):
        self.assertEqual(
            findmy_person.clean_fields(["Chicago, IL", None, "Amira"]),
            ["Chicago, IL", "Amira"],
        )

    def test_preserves_unrecognized_combined_staleness(self):
        self.assertEqual(
            findmy_person.parse_row_fields(
                ["Chicago, IL, Yesterday", "1,736 mi", "Amira"]
            ),
            row("Amira", "Chicago, IL", "Yesterday", "1,736 mi"),
        )

    def test_preserves_unrecognized_separate_staleness(self):
        self.assertEqual(
            findmy_person.parse_row_fields(
                ["Chicago, IL", "Location Sharing Paused", "Amira"]
            ),
            row("Amira", "Chicago, IL", "Location Sharing Paused"),
        )

    def test_select_people_skips_mutation_when_already_selected(self):
        runner = findmy_person.AppleScriptRunner()
        with (
            patch.object(runner, "_people_selected", return_value=True),
            patch.object(runner, "_run") as run,
        ):
            runner.select_people()

        run.assert_not_called()


class FakeRunner:
    def __init__(
        self, pages, fail_read_after=None, start_index=0, details=None
    ):
        self.details = details or {}
        self.details_calls = []
        self.pages = pages
        self.index = start_index
        self.fail_read_after = fail_read_after
        self.read_calls = 0
        self.up_calls = 0
        self.down_calls = 0
        self.scroll_calls = []
        self.closed = False

    def ensure_open(self):
        pass

    def select_people(self):
        pass

    def read_rows(self):
        self.read_calls += 1
        if (
            self.fail_read_after is not None
            and self.read_calls > self.fail_read_after
        ):
            raise findmy_person.FindMyError("later read failed")
        return self.pages[self.index]

    def scroll_up(self):
        self.up_calls += 1
        self.scroll_calls.append("up")
        if self.index > 0:
            self.index -= 1
            return True
        return False

    def scroll_down(self):
        self.down_calls += 1
        self.scroll_calls.append("down")
        if self.index >= len(self.pages) - 1:
            return False
        self.index += 1
        return True

    def read_details(self, name):
        self.details_calls.append(name)
        return findmy_person.parse_details(name, self.details[name])

    def close(self):
        self.closed = True


if __name__ == "__main__":
    unittest.main()
