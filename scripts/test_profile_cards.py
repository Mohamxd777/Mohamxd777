import unittest
from datetime import date, datetime, timezone
from xml.etree import ElementTree
from update_profile_cards import streaks, render_cards


class StreakTests(unittest.TestCase):
    def test_today_extends_run(self):
        current, longest = streaks({"2026-12-18": 2, "2026-12-19": 1, "2026-12-20": 6}, date(2026, 12, 20))
        self.assertEqual(current, (3, date(2026, 12, 18), date(2026, 12, 20)))
        self.assertEqual(current, longest)

    def test_unfinished_today_keeps_yesterday(self):
        self.assertEqual(streaks({"2026-12-19": 1}, date(2026, 12, 20))[0][0], 1)

    def test_gap_breaks_run(self):
        self.assertEqual(streaks({"2026-12-18": 3, "2026-12-20": 1}, date(2026, 12, 20))[0][0], 1)

    def test_old_run_is_not_current(self):
        self.assertEqual(streaks({"2026-12-18": 3}, date(2026, 12, 20))[0][0], 0)

    def test_year_boundary(self):
        self.assertEqual(streaks({"2025-12-31": 1, "2026-01-01": 1}, date(2026, 1, 1))[0][0], 2)

    def test_rendered_cards_use_input_counts(self):
        counts = {"2026-12-19": 1, "2026-12-20": 6}
        calendar = {"totalContributions": 7, "weeks": [{"contributionDays": [{"date": day, "contributionCount": count} for day, count in counts.items()]}]}
        user = {"repositories": {"totalCount": 9}, "followers": {"totalCount": 4}}
        a, b, summary = render_cards(counts, calendar, user, 12, datetime(2026, 12, 20, tzinfo=timezone.utc))
        for svg in [a, b]:
            ElementTree.fromstring(svg)
        self.assertEqual(summary["today"], 6)
        self.assertEqual(summary["current_streak"], 2)
        self.assertIn("last 12 months: 7", b)
        self.assertIn("public owned repositories: 12", b)


if __name__ == "__main__":
    unittest.main()
