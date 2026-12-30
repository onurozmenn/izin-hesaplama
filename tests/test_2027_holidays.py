import unittest

from app import calculate_plan
from main import (
    get_eid_al_adha_celebrations,
    get_half_day_holidays,
    get_ramadan_celebrations,
)


class Official2027HolidayTests(unittest.TestCase):
    def test_religious_holidays_match_the_official_calendar(self):
        self.assertEqual(
            get_ramadan_celebrations(2027),
            ["2027-03-09", "2027-03-10", "2027-03-11"],
        )
        self.assertEqual(
            get_eid_al_adha_celebrations(2027),
            ["2027-05-16", "2027-05-17", "2027-05-18", "2027-05-19"],
        )
        self.assertEqual(get_half_day_holidays(2027), ["2027-03-08"])

    def test_planner_does_not_recommend_full_leave_on_bayram_days(self):
        plan = calculate_plan(2027, 14, False)
        leaves_by_date = {leave["date"]: leave for leave in plan["leaves"]}

        self.assertNotIn("2027-03-09", leaves_by_date)
        self.assertNotIn("2027-03-10", leaves_by_date)
        self.assertNotIn("2027-03-11", leaves_by_date)
        self.assertEqual(leaves_by_date["2027-03-08"]["leaveDays"], 0.5)
        self.assertEqual(leaves_by_date["2027-03-12"]["leaveDays"], 1)


if __name__ == "__main__":
    unittest.main()
