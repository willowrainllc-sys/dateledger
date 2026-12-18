"""DATELEDGER named edge-case test suite.

Run with ONE command from a clean checkout:
    python -m unittest discover -s tests -v

Every test name states the edge case it covers. Categories: time zones,
leap years, DST, month boundaries, empty / malformed / huge / ambiguous
inputs, reversed ranges, business-day arithmetic.
"""
import unittest
from datetime import date

from dateledger import (
    AmbiguousDateError, EmptyInputError, MalformedDateError,
    RangeTooLargeError, ReversedRangeError, UnknownTimezoneError,
    add_business_days, add_duration, add_months, elapsed_hours,
    parse_date, parse_range,
)

REF_MONDAY = date(2026, 12, 14)  # a Monday, used as relative-date reference


class TestBasicParsing(unittest.TestCase):
    def test_iso_date_parses(self):
        self.assertEqual(parse_date("2026-11-23"), date(2026, 11, 23))

    def test_month_name_first_parses(self):
        self.assertEqual(parse_date("Nov 23, 2026"), date(2026, 11, 23))

    def test_day_month_name_parses(self):
        self.assertEqual(parse_date("23 November 2026"), date(2026, 11, 23))

    def test_ordinal_suffix_parses(self):
        self.assertEqual(parse_date("Nov 3rd, 2026"), date(2026, 11, 3))

    def test_unambiguous_slash_us_parses(self):
        self.assertEqual(parse_date("11/23/2026"), date(2026, 11, 23))

    def test_unambiguous_slash_eu_parses(self):
        self.assertEqual(parse_date("23/11/2026"), date(2026, 11, 23))

    def test_relative_next_weekday(self):
        # REF is Monday Dec 14 2026; next Tue is Dec 15
        self.assertEqual(parse_date("next Tue", reference=REF_MONDAY),
                         date(2026, 12, 15))

    def test_relative_next_same_weekday_is_plus_7(self):
        self.assertEqual(parse_date("next Mon", reference=REF_MONDAY),
                         date(2026, 12, 21))

    def test_relative_last_weekday(self):
        self.assertEqual(parse_date("last Fri", reference=REF_MONDAY),
                         date(2026, 12, 11))

    def test_today_tomorrow_yesterday_against_reference(self):
        self.assertEqual(parse_date("today", reference=REF_MONDAY), REF_MONDAY)
        self.assertEqual(parse_date("tomorrow", reference=REF_MONDAY),
                         date(2026, 12, 15))
        self.assertEqual(parse_date("yesterday", reference=REF_MONDAY),
                         date(2026, 12, 13))


class TestLeapYears(unittest.TestCase):
    def test_leap_year_feb29_valid(self):
        self.assertEqual(parse_date("2024-02-29"), date(2024, 2, 29))

    def test_non_leap_year_feb29_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_date("2026-02-29")

    def test_century_year_1900_not_leap(self):
        with self.assertRaises(MalformedDateError):
            parse_date("1900-02-29")

    def test_century_year_2000_is_leap(self):
        self.assertEqual(parse_date("2000-02-29"), date(2000, 2, 29))

    def test_feb30_always_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_date("2024-02-30")

    def test_range_spanning_feb29_counts_it(self):
        rng = parse_range("2024-02-28..2024-03-01")
        self.assertEqual(rng.days_inclusive, 3)


class TestMonthBoundaries(unittest.TestCase):
    def test_add_months_jan31_clamps_to_feb28(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))

    def test_add_months_jan31_clamps_to_feb29_in_leap_year(self):
        self.assertEqual(add_months(date(2024, 1, 31), 1), date(2024, 2, 29))

    def test_add_months_crosses_year_boundary(self):
        self.assertEqual(add_months(date(2026, 12, 15), 1), date(2027, 1, 15))

    def test_add_months_negative_crosses_year_boundary(self):
        self.assertEqual(add_months(date(2026, 1, 15), -1), date(2025, 12, 15))

    def test_add_duration_one_month_from_jan31(self):
        self.assertEqual(add_duration(date(2026, 1, 31), "1mo"), date(2026, 2, 28))

    def test_add_duration_one_year_from_feb29_clamps(self):
        self.assertEqual(add_duration(date(2024, 2, 29), "1y"), date(2025, 2, 28))

    def test_range_across_month_boundary(self):
        rng = parse_range("2026-11-29..2026-12-02")
        self.assertEqual(rng.days_inclusive, 4)

    def test_range_across_year_boundary(self):
        rng = parse_range("2026-12-30..2027-01-02")
        self.assertEqual(rng.days_inclusive, 4)


class TestDSTAndTimezones(unittest.TestCase):
    def test_dst_spring_forward_day_is_23_hours(self):
        # America/Chicago springs forward Sun Mar 8, 2026
        self.assertEqual(
            elapsed_hours("2026-03-08T00:00", "2026-03-09T00:00",
                          "America/Chicago"), 23.0)

    def test_dst_fall_back_day_is_25_hours(self):
        # America/Chicago falls back Sun Nov 1, 2026
        self.assertEqual(
            elapsed_hours("2026-11-01T00:00", "2026-11-02T00:00",
                          "America/Chicago"), 25.0)

    def test_ordinary_day_is_24_hours(self):
        self.assertEqual(
            elapsed_hours("2026-12-10T00:00", "2026-12-11T00:00",
                          "America/Chicago"), 24.0)

    def test_utc_day_is_24_hours_even_on_dst_dates(self):
        self.assertEqual(
            elapsed_hours("2026-03-08T00:00", "2026-03-09T00:00", "UTC"), 24.0)

    def test_dst_gap_local_time_rejected(self):
        # 02:30 on Mar 8, 2026 never happens in Chicago
        with self.assertRaises(MalformedDateError):
            elapsed_hours("2026-03-08T02:30", "2026-03-08T04:30",
                          "America/Chicago")

    def test_dst_fold_local_time_is_ambiguous(self):
        # 01:30 on Nov 1, 2026 happens twice in Chicago
        with self.assertRaises(AmbiguousDateError):
            elapsed_hours("2026-11-01T01:30", "2026-11-01T03:30",
                          "America/Chicago")

    def test_unknown_timezone_rejected(self):
        with self.assertRaises(UnknownTimezoneError):
            elapsed_hours("2026-01-01T00:00", "2026-01-02T00:00", "Mars/Olympus")

    def test_southern_hemisphere_dst_direction(self):
        # Sydney springs forward Oct 4, 2026 (their spring is in October)
        self.assertEqual(
            elapsed_hours("2026-10-04T00:00", "2026-10-05T00:00",
                          "Australia/Sydney"), 23.0)


class TestRanges(unittest.TestCase):
    def test_iso_range_with_dotdot(self):
        rng = parse_range("2026-11-23..2026-11-27")
        self.assertEqual((rng.days_inclusive, rng.days_exclusive), (5, 4))

    def test_range_with_arrow_separator(self):
        rng = parse_range("2026-11-23→2026-11-27")
        self.assertEqual(rng.days_inclusive, 5)

    def test_range_with_to_separator(self):
        rng = parse_range("2026-11-23 to 2026-11-27")
        self.assertEqual(rng.days_inclusive, 5)

    def test_same_month_hyphen_range(self):
        rng = parse_range("Nov 23-27, 2026")
        self.assertEqual((rng.start, rng.end),
                         (date(2026, 11, 23), date(2026, 11, 27)))

    def test_single_date_is_one_day_range(self):
        rng = parse_range("2026-11-23")
        self.assertEqual(rng.days_inclusive, 1)

    def test_next_weekday_shorthand_range(self):
        rng = parse_range("next Tue→Fri", reference=REF_MONDAY)
        self.assertEqual((rng.start, rng.end),
                         (date(2026, 12, 15), date(2026, 12, 18)))

    def test_reversed_range_rejected(self):
        with self.assertRaises(ReversedRangeError):
            parse_range("2026-11-27..2026-11-23")

    def test_range_missing_endpoint_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_range("2026-11-23..")


class TestBusinessDays(unittest.TestCase):
    def test_business_days_skip_weekend(self):
        # Fri Nov 20 .. Mon Nov 23 2026: Fri + Mon = 2
        rng = parse_range("2026-11-20..2026-11-23")
        self.assertEqual(rng.business_days(), 2)

    def test_business_days_skip_holidays(self):
        rng = parse_range("2026-11-20..2026-11-23")
        self.assertEqual(rng.business_days(holidays={date(2026, 11, 23)}), 1)

    def test_add_business_days_forward_over_weekend(self):
        # Fri Dec 18 2026 + 1 business day = Mon Dec 21
        self.assertEqual(add_business_days(date(2026, 12, 18), 1),
                         date(2026, 12, 21))

    def test_add_business_days_backwards_over_weekend(self):
        self.assertEqual(add_business_days(date(2026, 12, 21), -1),
                         date(2026, 12, 18))

    def test_add_business_days_zero_is_identity_on_weekend(self):
        self.assertEqual(add_business_days(date(2026, 12, 19), 0),
                         date(2026, 12, 19))

    def test_weekend_only_range_has_zero_business_days(self):
        rng = parse_range("2026-12-19..2026-12-20")  # Sat..Sun
        self.assertEqual(rng.business_days(), 0)


class TestHostileInputs(unittest.TestCase):
    def test_empty_string_rejected(self):
        with self.assertRaises(EmptyInputError):
            parse_date("")

    def test_whitespace_only_rejected(self):
        with self.assertRaises(EmptyInputError):
            parse_range("   ")

    def test_none_rejected(self):
        with self.assertRaises(EmptyInputError):
            parse_date(None)

    def test_garbage_text_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_date("banana")

    def test_month_13_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_date("2026-13-01")

    def test_day_zero_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_date("2026-11-00")

    def test_slash_date_with_no_valid_month_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_date("13/13/2026")

    def test_ambiguous_slash_date_rejected_without_style(self):
        with self.assertRaises(AmbiguousDateError):
            parse_date("03/04/2026")

    def test_ambiguous_slash_date_resolved_by_us_style(self):
        self.assertEqual(parse_date("03/04/2026", style="US"), date(2026, 3, 4))

    def test_ambiguous_slash_date_resolved_by_eu_style(self):
        self.assertEqual(parse_date("03/04/2026", style="EU"), date(2026, 4, 3))

    def test_same_number_slash_date_is_not_ambiguous(self):
        self.assertEqual(parse_date("05/05/2026"), date(2026, 5, 5))

    def test_huge_range_rejected(self):
        with self.assertRaises(RangeTooLargeError):
            parse_range("1800-01-01..2026-01-01")

    def test_overlong_input_rejected(self):
        with self.assertRaises(RangeTooLargeError):
            parse_range("2026-01-01.." + "x" * 600)

    def test_huge_duration_rejected(self):
        with self.assertRaises(RangeTooLargeError):
            add_duration(date(2026, 1, 1), "999999999d")

    def test_malformed_duration_rejected(self):
        with self.assertRaises(MalformedDateError):
            add_duration(date(2026, 1, 1), "a while")

    def test_empty_duration_rejected(self):
        with self.assertRaises(EmptyInputError):
            add_duration(date(2026, 1, 1), "")

    def test_sql_injection_looking_input_is_just_malformed(self):
        with self.assertRaises(MalformedDateError):
            parse_date("2026-01-01'; DROP TABLE dates; --")

    def test_year_overflow_on_add_rejected(self):
        with self.assertRaises(RangeTooLargeError):
            add_duration(date(9999, 12, 31), "1d")

    def test_same_month_range_with_invalid_start_day_rejected(self):
        # Nov has 30 days: "Nov 31-27, 2026" must fail as MalformedDateError,
        # never escape as a bare ValueError (the CLI would print a traceback).
        with self.assertRaises(MalformedDateError):
            parse_range("Nov 31-27, 2026")

    def test_same_month_range_with_feb30_rejected(self):
        with self.assertRaises(MalformedDateError):
            parse_range("Feb 30-31, 2024")

    def test_same_month_range_reversed_rejected(self):
        with self.assertRaises(ReversedRangeError):
            parse_range("Nov 27-23, 2026")


class TestCLI(unittest.TestCase):
    """The README promises: bad input prints a clear error and exits 2 —
    never a traceback. These tests hold the CLI to that promise."""

    def _run_cli(self, argv):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from dateledger.cli import main
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_empty_string_is_a_clean_error(self):
        code, _out, err = self._run_cli([""])
        self.assertEqual(code, 2)
        self.assertIn("empty", err)
        self.assertNotIn("Traceback", err)

    def test_cli_same_month_invalid_day_is_a_clean_error(self):
        code, _out, err = self._run_cli(["Nov 31-27, 2026"])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_cli_garbage_is_a_clean_error(self):
        code, _out, err = self._run_cli(["garbage!!"])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_cli_valid_range_exits_zero(self):
        code, out, _err = self._run_cli(["2026-11-23..2026-11-27"])
        self.assertEqual(code, 0)
        self.assertIn("days_inclusive: 5", out)


if __name__ == "__main__":
    unittest.main()
