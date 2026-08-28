import json
import unittest
from unittest.mock import patch

import findmy_person


class ParseRowLabelTest(unittest.TestCase):
    def test_parses_home_with_thousands_distance(self):
        self.assertEqual(
            findmy_person.parse_row_label(
                "Helishibat, Home , 8 min. ago, 2,187 mi"
            ),
            {
                "name": "Helishibat",
                "location": "Home",
                "staleness": "8 min. ago",
                "distance": "2,187 mi",
            },
        )

    def test_preserves_city_and_state(self):
        self.assertEqual(
            findmy_person.parse_row_label(
                "Natasha ☀️, Seattle, WA , 4 min. ago, 0.6 mi"
            ),
            {
                "name": "Natasha ☀️",
                "location": "Seattle, WA",
                "staleness": "4 min. ago",
                "distance": "0.6 mi",
            },
        )

    def test_parses_location_without_staleness_or_distance(self):
        self.assertEqual(
            findmy_person.parse_row_label("Me, Seattle, WA"),
            {
                "name": "Me",
                "location": "Seattle, WA",
                "staleness": "",
                "distance": "",
            },
        )

    def test_parses_status_without_location(self):
        self.assertEqual(
            findmy_person.parse_row_label("Alice, Paused"),
            {
                "name": "Alice",
                "location": "",
                "staleness": "Paused",
                "distance": "",
            },
        )

    def test_parses_comma_in_known_display_name(self):
        self.assertEqual(
            findmy_person.parse_row_label(
                "Smith, John, Seattle, WA , Now, 1 mi",
                known_name="Smith, John",
            ),
            {
                "name": "Smith, John",
                "location": "Seattle, WA",
                "staleness": "Now",
                "distance": "1 mi",
            },
        )

    def test_unrecognized_row_error_does_not_echo_private_text(self):
        private_label = "Private Person Secret Location"
        with self.assertRaises(findmy_person.FindMyError) as caught:
            findmy_person.parse_row_label(private_label)
        self.assertNotIn(private_label, str(caught.exception))


class FindPersonTest(unittest.TestCase):
    def test_paginates_in_background_until_target_is_visible(self):
        runner = FakePeekaboo(
            pages=[
                page("Me, Seattle, WA", "Natasha, Seattle, WA , Now, 1 mi"),
                page(
                    "Natasha, Seattle, WA , Now, 1 mi",
                    "Kaleb Cole, Seattle, WA , 2 min. ago, 1 mi",
                ),
                page(
                    "Kaleb Cole, Seattle, WA , 2 min. ago, 1 mi",
                    "Helishibat, Home , 8 min. ago, 2,187 mi",
                ),
            ]
        )

        result = findmy_person.find_person("Helishibat", runner=runner)

        self.assertEqual(result["name"], "Helishibat")
        self.assertEqual(result["location"], "Home")
        self.assertEqual(result["staleness"], "8 min. ago")
        self.assertNotIn("--foreground", " ".join(runner.calls))
        self.assertGreaterEqual(
            sum("scroll --direction down" in call for call in runner.calls),
            2,
        )
        self.assertTrue(
            any("scroll --direction up" in call for call in runner.calls)
        )
        self.assertTrue(
            all(
                "--window-id 123" in call
                for call in runner.calls
                if call.startswith(("click ", "scroll "))
            )
        )

    def test_selects_people_tab_without_foregrounding(self):
        runner = FakePeekaboo(
            pages=[page("Helishibat, Home , Now, 2,187 mi", selected=False)]
        )

        result = findmy_person.find_person("Helishibat", runner=runner)

        self.assertEqual(result["name"], "Helishibat")
        self.assertTrue(any(" click " in f" {call} " for call in runner.calls))
        self.assertNotIn("--foreground", " ".join(runner.calls))

    def test_retries_window_inventory_while_find_my_starts(self):
        runner = FakePeekaboo(
            pages=[page("Helishibat, Home , Now, 2,187 mi")],
            missing_window_attempts=2,
        )

        result = findmy_person.find_person(
            "Helishibat", runner=runner, sleep=lambda _: None
        )

        self.assertEqual(result["name"], "Helishibat")
        self.assertEqual(
            sum(call.startswith("window list") for call in runner.calls),
            3,
        )

    def test_retries_capture_while_new_window_gets_attributed(self):
        runner = FakePeekaboo(
            pages=[page("Helishibat, Home , Now, 2,187 mi")],
            failed_see_attempts=2,
        )

        result = findmy_person.find_person(
            "Helishibat", runner=runner, sleep=lambda _: None
        )

        self.assertEqual(result["name"], "Helishibat")
        self.assertGreaterEqual(
            sum(call.startswith("see ") for call in runner.calls),
            3,
        )

    def test_rejects_empty_name_without_returning_someone_else(self):
        runner = FakePeekaboo(
            pages=[page("Me, Seattle, WA", "Alice, Home , Now, 1 mi")]
        )

        with self.assertRaisesRegex(
            findmy_person.FindMyError, "person name is required"
        ):
            findmy_person.find_person("  ", runner=runner)

    def test_rejects_ambiguous_partial_name_without_listing_matches(self):
        runner = FakePeekaboo(
            pages=[
                page(
                    "Alex Smith, Seattle, WA , Now, 1 mi",
                    "Alex Jones, Seattle, WA , Now, 2 mi",
                )
            ]
        )

        with self.assertRaises(findmy_person.FindMyError) as caught:
            findmy_person.find_person("Alex", runner=runner)
        self.assertEqual(str(caught.exception), "ambiguous person name")

    def test_rejects_duplicate_exact_names(self):
        runner = FakePeekaboo(
            pages=[
                page(
                    "Anchor, Seattle, WA , Now, 1 mi",
                    "Alice, Seattle, WA , Now, 2 mi",
                ),
                page(
                    "Anchor, Seattle, WA , Now, 1 mi",
                    "Alice, Bellevue, WA , Now, 9 mi",
                ),
            ]
        )

        with self.assertRaises(findmy_person.FindMyError) as caught:
            findmy_person.find_person("Alice", runner=runner)
        self.assertEqual(str(caught.exception), "ambiguous person name")

    def test_rejects_failed_people_tab_selection(self):
        runner = FakePeekaboo(
            pages=[
                page(
                    "Helishibat's iPhone, Home , Now, 2,187 mi",
                    selected=False,
                )
            ],
            click_succeeds=False,
        )

        with self.assertRaisesRegex(
            findmy_person.FindMyError, "People tab"
        ):
            findmy_person.find_person("Helishibat", runner=runner)

    def test_reports_page_limit_instead_of_false_not_found(self):
        runner = FakePeekaboo(
            pages=[
                page(
                    "Anchor, Seattle, WA , Now, 1 mi",
                    "Alice, Seattle, WA , Now, 2 mi",
                ),
                page(
                    "Anchor, Seattle, WA , Now, 1 mi",
                    "Bob, Seattle, WA , Now, 3 mi",
                ),
            ]
        )

        with self.assertRaisesRegex(
            findmy_person.FindMyError, "page limit"
        ):
            findmy_person.find_person(
                "Helishibat", runner=runner, max_pages=1
            )

    def test_recaptures_after_indeterminate_scroll(self):
        runner = FakePeekaboo(
            pages=[
                page(
                    "Anchor, Seattle, WA , Now, 1 mi",
                    "Alice, Seattle, WA , Now, 2 mi",
                ),
                page(
                    "Alice, Seattle, WA , Now, 2 mi",
                    "Helishibat, Home , Now, 2,187 mi",
                ),
            ],
            failed_scroll_attempts=1,
        )

        result = findmy_person.find_person("Helishibat", runner=runner)

        self.assertEqual(result["name"], "Helishibat")

    def test_closes_command_owned_runner_after_query(self):
        runner = FakePeekaboo(
            pages=[page("Helishibat, Home , Now, 2,187 mi")]
        )
        with patch.object(findmy_person, "PeekabooRunner", return_value=runner):
            result = findmy_person.find_person(
                "Helishibat", sleep=lambda _: None
            )

        self.assertEqual(result["name"], "Helishibat")
        self.assertTrue(runner.closed)


def page(*labels, selected=True):
    elements = [
        {
            "id": "people-tab",
            "role": "checkbox",
            "label": "People",
            "is_selected": selected,
        },
        {"id": "people-table", "role": "group", "label": "table"},
    ]
    elements.extend(
        {
            "id": f"row-{index}",
            "identifier": "HomeElementCell",
            "label": label,
        }
        for index, label in enumerate(labels)
    )
    return {
        "success": True,
        "data": {
            "snapshot_id": f"snapshot-{abs(hash(labels))}",
            "ui_elements": elements,
        },
    }


class FakePeekaboo:
    def __init__(
        self,
        pages,
        missing_window_attempts=0,
        failed_see_attempts=0,
        click_succeeds=True,
        failed_scroll_attempts=0,
    ):
        self.pages = pages
        self.page_index = 0
        self.calls = []
        self.missing_window_attempts = missing_window_attempts
        self.failed_see_attempts = failed_see_attempts
        self.click_succeeds = click_succeeds
        self.failed_scroll_attempts = failed_scroll_attempts
        self.closed = False

    def run(self, args):
        self.calls.append(" ".join(args))
        if args[0] == "window":
            if self.missing_window_attempts:
                self.missing_window_attempts -= 1
                return {"success": True, "data": {"windows": []}}
            return {
                "success": True,
                "data": {
                    "windows": [
                        {
                            "window_id": 123,
                            "window_title": "Find My",
                            "is_on_screen": True,
                            "bounds": {"height": 768, "width": 1024},
                        }
                    ]
                },
            }
        if args[0] == "see":
            if self.failed_see_attempts:
                self.failed_see_attempts -= 1
                raise findmy_person.FindMyError(
                    "Bridge operation target attribution failed"
                )
            return self.pages[self.page_index]
        if args[0] == "click":
            if self.click_succeeds:
                self.pages[self.page_index]["data"]["ui_elements"][0][
                    "is_selected"
                ] = True
            return {"success": True}
        if args[0] == "scroll":
            direction = args[args.index("--direction") + 1]
            if direction == "up":
                self.page_index = max(self.page_index - 1, 0)
            else:
                self.page_index = min(
                    self.page_index + 1, len(self.pages) - 1
                )
            if direction == "down" and self.failed_scroll_attempts:
                self.failed_scroll_attempts -= 1
                raise findmy_person.FindMyError(
                    "peekaboo scroll failed", code="INTERACTION_FAILED"
                )
            return {"success": True}
        raise AssertionError(f"unexpected Peekaboo command: {json.dumps(args)}")

    def close(self):
        self.closed = True


if __name__ == "__main__":
    unittest.main()
