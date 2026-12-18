"""DATELEDGER core: date-range and deadline arithmetic.

Precision-lane design rules:
- Every invalid input fails loudly with a specific DateLedgerError subclass.
- Ambiguous input is never guessed: it raises AmbiguousDateError unless the
  caller passes an explicit style hint.
- All arithmetic is calendar-correct: leap years, month-end clamping, DST
  transitions (via zoneinfo) are handled explicitly, never by adding
  86400-second chunks to aware datetimes.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MAX_RANGE_DAYS = 366 * 100  # 100 years: anything larger is "huge input"
MAX_YEAR = 9999
MIN_YEAR = 1


class DateLedgerError(ValueError):
    """Base class for every DATELEDGER failure."""


class EmptyInputError(DateLedgerError):
    """Raised on empty / whitespace-only input."""


class MalformedDateError(DateLedgerError):
    """Raised when input cannot be parsed as a date at all."""


class AmbiguousDateError(DateLedgerError):
    """Raised when a date has two plausible readings and no style hint."""


class ReversedRangeError(DateLedgerError):
    """Raised when a range's end is before its start."""


class RangeTooLargeError(DateLedgerError):
    """Raised when a range or shift exceeds the supported bounds."""


class UnknownTimezoneError(DateLedgerError):
    """Raised for a timezone name zoneinfo cannot resolve."""


MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
WEEKDAYS = {
    "mon": 0, "monday": 0, "tue": 1, "tues": 1, "tuesday": 1, "wed": 2,
    "wednesday": 2, "thu": 3, "thur": 3, "thurs": 3, "thursday": 3,
    "fri": 4, "friday": 4, "sat": 5, "saturday": 5, "sun": 6, "sunday": 6,
}

_ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_SLASH_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_MONTH_NAME_FIRST_RE = re.compile(
    r"^([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$")
_DAY_MONTH_NAME_RE = re.compile(
    r"^(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})$")
_RELATIVE_RE = re.compile(
    r"^(next|last|this)\s+([A-Za-z]+)$", re.IGNORECASE)
_DURATION_RE = re.compile(r"^([+-]?\d+)\s*(d|day|days|w|week|weeks|mo|month|months|y|year|years)$",
                          re.IGNORECASE)


def get_tz(name: str | None):
    """Resolve a timezone name, failing loudly on unknown names."""
    if name is None:
        return timezone.utc
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise UnknownTimezoneError(f"unknown timezone: {name!r}") from exc


def _checked_date(year: int, month: int, day: int, raw: str) -> date:
    if not (MIN_YEAR <= year <= MAX_YEAR):
        raise MalformedDateError(f"year out of range in {raw!r}: {year}")
    try:
        return date(year, month, day)
    except ValueError as exc:
        # e.g. Feb 29 on a non-leap year, Feb 30, month 13
        raise MalformedDateError(f"invalid calendar date {raw!r}: {exc}") from exc


def parse_date(text: str, *, style: str | None = None,
               reference: date | None = None) -> date:
    """Parse one date. style is 'US' (M/D/Y) or 'EU' (D/M/Y) and is required
    to resolve a slash date whose day and month are both <= 12 and unequal."""
    if text is None or not str(text).strip():
        raise EmptyInputError("empty date input")
    raw = str(text).strip()
    low = raw.lower()

    if low in ("today", "tomorrow", "yesterday"):
        ref = reference or date.today()
        return ref + {"today": timedelta(0), "tomorrow": timedelta(days=1),
                      "yesterday": timedelta(days=-1)}[low]

    m = _RELATIVE_RE.match(raw)
    if m:
        word = WEEKDAYS.get(m.group(2).lower())
        if word is None:
            raise MalformedDateError(f"unknown weekday in {raw!r}")
        ref = reference or date.today()
        delta = (word - ref.weekday()) % 7
        direction = m.group(1).lower()
        if direction == "next":
            if delta == 0:
                delta = 7
            return ref + timedelta(days=delta)
        if direction == "last":
            back = (ref.weekday() - word) % 7
            if back == 0:
                back = 7
            return ref - timedelta(days=back)
        return ref + timedelta(days=delta)  # "this <weekday>"

    m = _ISO_RE.match(raw)
    if m:
        return _checked_date(int(m.group(1)), int(m.group(2)), int(m.group(3)), raw)

    m = _SLASH_RE.match(raw)
    if m:
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 12 and b > 12:
            raise MalformedDateError(f"no valid month in slash date {raw!r}")
        if a > 12:  # only D/M/Y can be right
            return _checked_date(year, b, a, raw)
        if b > 12:  # only M/D/Y can be right
            return _checked_date(year, a, b, raw)
        if a == b:
            return _checked_date(year, a, b, raw)
        if style is None:
            raise AmbiguousDateError(
                f"ambiguous slash date {raw!r}: could be M/D/Y or D/M/Y; "
                "pass style='US' or style='EU'")
        if style.upper() == "US":
            return _checked_date(year, a, b, raw)
        if style.upper() == "EU":
            return _checked_date(year, b, a, raw)
        raise MalformedDateError(f"unknown style {style!r}; use 'US' or 'EU'")

    m = _MONTH_NAME_FIRST_RE.match(raw)
    if m and m.group(1).lower() in MONTHS:
        return _checked_date(int(m.group(3)), MONTHS[m.group(1).lower()],
                             int(m.group(2)), raw)
    m = _DAY_MONTH_NAME_RE.match(raw)
    if m and m.group(2).lower() in MONTHS:
        return _checked_date(int(m.group(3)), MONTHS[m.group(2).lower()],
                             int(m.group(1)), raw)

    raise MalformedDateError(f"unrecognised date format: {raw!r}")


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date  # inclusive

    def __post_init__(self):
        if self.end < self.start:
            raise ReversedRangeError(
                f"range end {self.end} is before start {self.start}")
        span = (self.end - self.start).days + 1
        if span > MAX_RANGE_DAYS:
            raise RangeTooLargeError(
                f"range spans {span} days; maximum is {MAX_RANGE_DAYS}")

    @property
    def days_inclusive(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def days_exclusive(self) -> int:
        return (self.end - self.start).days

    def business_days(self, holidays: set[date] | None = None) -> int:
        holidays = holidays or set()
        count, cur = 0, self.start
        while cur <= self.end:
            if cur.weekday() < 5 and cur not in holidays:
                count += 1
            cur += timedelta(days=1)
        return count

    def dates(self):
        cur = self.start
        while cur <= self.end:
            yield cur
            cur += timedelta(days=1)


_RANGE_SEPARATORS = ["→", "->", "..", " to ", "–", "—"]


def _split_range(raw: str):
    for sep in _RANGE_SEPARATORS:
        if sep in raw:
            left, right = raw.split(sep, 1)
            return left.strip(), right.strip(), sep
    # "Nov 23-27, 2026" / "Nov 23 - 27, 2026": hyphen inside one month
    m = re.match(r"^([A-Za-z]+)\s+(\d{1,2})\s*-\s*(\d{1,2}),?\s+(\d{4})$", raw)
    if m and m.group(1).lower() in MONTHS:
        month = MONTHS[m.group(1).lower()]
        year = int(m.group(4))
        start = _checked_date(year, month, int(m.group(2)), raw)
        end = _checked_date(year, month, int(m.group(3)), raw)
        return (start.isoformat(), end.isoformat(), "-same-month")
    # "2026-11-23 - 2026-11-27": hyphen with spaces around it
    if " - " in raw:
        left, right = raw.split(" - ", 1)
        return left.strip(), right.strip(), " - "
    return None


def parse_range(text: str, *, style: str | None = None,
                reference: date | None = None) -> DateRange:
    """Parse a date range. A single date is a one-day range."""
    if text is None or not str(text).strip():
        raise EmptyInputError("empty range input")
    raw = str(text).strip()
    if len(raw) > 500:
        raise RangeTooLargeError("range input exceeds 500 characters")
    split = _split_range(raw)
    if split is None:
        single = parse_date(raw, style=style, reference=reference)
        return DateRange(single, single)
    left, right, _sep = split
    if not left or not right:
        raise MalformedDateError(f"range {raw!r} is missing an endpoint")
    # "next Tue→Fri": a bare weekday on the right inherits the left's week
    if re.fullmatch(r"[A-Za-z]+", right) and right.lower() in WEEKDAYS:
        start = parse_date(left, style=style, reference=reference)
        target = WEEKDAYS[right.lower()]
        delta = (target - start.weekday()) % 7
        return DateRange(start, start + timedelta(days=delta))
    start = parse_date(left, style=style, reference=reference)
    end = parse_date(right, style=style, reference=reference)
    return DateRange(start, end)  # DateRange itself rejects reversed ranges


def add_months(d: date, months: int) -> date:
    """Calendar month addition with month-end clamping:
    Jan 31 + 1 month -> Feb 28 (or Feb 29 in a leap year)."""
    total = (d.year * 12 + (d.month - 1)) + months
    year, month0 = divmod(total, 12)
    if not (MIN_YEAR <= year <= MAX_YEAR):
        raise RangeTooLargeError(f"result year {year} out of range")
    month = month0 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def add_duration(d: date, spec: str) -> date:
    """Add a duration spec like '3d', '2w', '1mo', '1y' (sign allowed)."""
    if spec is None or not str(spec).strip():
        raise EmptyInputError("empty duration input")
    m = _DURATION_RE.match(str(spec).strip())
    if not m:
        raise MalformedDateError(f"unrecognised duration: {spec!r}")
    n = int(m.group(1))
    if abs(n) > 100000:
        raise RangeTooLargeError(f"duration magnitude too large: {n}")
    unit = m.group(2).lower()
    try:
        if unit in ("d", "day", "days"):
            return d + timedelta(days=n)
        if unit in ("w", "week", "weeks"):
            return d + timedelta(weeks=n)
        if unit in ("mo", "month", "months"):
            return add_months(d, n)
        return add_months(d, n * 12)  # years are calendar months x12
    except OverflowError as exc:
        raise RangeTooLargeError(f"duration {spec!r} overflows from {d}") from exc


def add_business_days(d: date, n: int, holidays: set[date] | None = None) -> date:
    """Move n business days from d (negative n moves backwards).
    n == 0 returns d unchanged, even on a weekend (documented decision)."""
    holidays = holidays or set()
    if abs(n) > MAX_RANGE_DAYS:
        raise RangeTooLargeError(f"business-day shift too large: {n}")
    step = 1 if n >= 0 else -1
    remaining, cur = abs(n), d
    while remaining:
        cur += timedelta(days=step)
        if cur.weekday() < 5 and cur not in holidays:
            remaining -= 1
    return cur


def elapsed_hours(start_local: str, end_local: str, tz_name: str) -> float:
    """True elapsed hours between two local wall-clock times in a zone.
    Across spring-forward this is 23h for a calendar day; across fall-back
    25h. Nonexistent / ambiguous wall times are rejected loudly."""
    tz = get_tz(tz_name)
    def _aware(s: str) -> datetime:
        if not s or not s.strip():
            raise EmptyInputError("empty datetime input")
        try:
            naive = datetime.fromisoformat(s.strip())
        except ValueError as exc:
            raise MalformedDateError(f"unrecognised datetime {s!r}") from exc
        if naive.tzinfo is not None:
            return naive.astimezone(tz)
        # Reject wall times that do not round-trip (DST gap / fold ambiguity
        # is resolved by fold=0 vs fold=1 disagreeing on the UTC offset for
        # the fold case; gap times fail the round-trip check).
        candidates = [naive.replace(tzinfo=tz, fold=f) for f in (0, 1)]
        utc_back = [c.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
                    for c in candidates]
        valid = [c for c, back in zip(candidates, utc_back) if back == naive]
        if not valid:
            raise MalformedDateError(
                f"local time {s!r} does not exist in {tz_name} (DST gap)")
        if len(valid) == 2 and valid[0].utcoffset() != valid[1].utcoffset():
            raise AmbiguousDateError(
                f"local time {s!r} is ambiguous in {tz_name} (DST fold)")
        return valid[0]
    start, end = _aware(start_local), _aware(end_local)
    if end < start:
        raise ReversedRangeError("end datetime is before start datetime")
    # Subtract in UTC: subtracting two aware datetimes that share one tzinfo
    # does wall-clock arithmetic in Python and would hide the DST hour.
    delta = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return delta.total_seconds() / 3600.0


def local_midnight(d: date, tz_name: str) -> datetime:
    return datetime.combine(d, time.min, tzinfo=get_tz(tz_name))
