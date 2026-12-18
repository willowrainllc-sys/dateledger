# DATELEDGER

Date-range and deadline arithmetic that **fails loudly** — built for the
**Precision** discipline of the Code Olympics Winter Championship 2026.

Deadline math across time zones, leap years, DST and month boundaries is
where software quietly goes wrong. DATELEDGER's answer is a small,
stdlib-only Python library + CLI where every rule is explicit, every edge
case is named, and ambiguous input is rejected instead of guessed.

## Run it

```bash
python -m dateledger "2026-11-23..2026-11-27"
python -m dateledger "Nov 23-27, 2026" --business
python -m dateledger "next Tue→Fri" --json
python -m dateledger add 2026-01-31 1mo
python -m dateledger business-add 2026-12-18 5
python -m dateledger hours 2026-03-08T00:00 2026-03-09T00:00 --tz America/Chicago
```

No installation, no dependencies: Python 3.11+ standard library only
(`zoneinfo` for time zones).

## Run the test suite (ONE command, from a clean checkout)

```bash
python -m unittest discover -s tests -t . -v
```

## What it parses

- ISO dates and ranges: `2026-11-23`, `2026-11-23..2026-11-27`
- Human formats: `Nov 23, 2026`, `23 November 2026`, `Nov 3rd, 2026`
- Same-month ranges: `Nov 23-27, 2026`
- Relative dates: `today`, `tomorrow`, `next Tue`, `last Fri`,
  `next Tue→Fri`
- Slash dates — **only when unambiguous** (see decisions)
- Durations: `3d`, `2w`, `1mo`, `1y` (calendar months/years, clamped)

## Named edge cases (each has a test with the same name in `tests/`)

- **Time zones:** unknown zone rejected; elapsed hours computed on true
  UTC instants, never 86400-second wall-clock chunks.
- **Leap years:** Feb 29 valid in 2024 and 2000, rejected in 2026 and
  1900; Feb 30 always rejected.
- **DST:** spring-forward day = 23 elapsed hours, fall-back day = 25
  (America/Chicago, verified for 2026); a wall time inside the DST gap is
  rejected as nonexistent; a wall time inside the DST fold is rejected as
  ambiguous; southern-hemisphere DST (Australia/Sydney) covered.
- **Month boundaries:** Jan 31 + 1 month clamps to Feb 28 (Feb 29 in a
  leap year); ranges across month and year boundaries.
- **Empty inputs:** `""`, whitespace-only and `None` raise
  `EmptyInputError`.
- **Malformed inputs:** garbage text, month 13, day 0, injection-looking
  strings — all raise `MalformedDateError`, never a traceback from the CLI.
- **Huge inputs:** ranges over 100 years, overlong input strings, and
  overflowing durations raise `RangeTooLargeError`.
- **Ambiguous inputs:** `03/04/2026` raises `AmbiguousDateError` unless
  the caller passes `style="US"` or `style="EU"`; DATELEDGER never guesses.
- **Reversed ranges** raise `ReversedRangeError`.
- **Business days:** weekends and caller-supplied holidays skipped in
  both directions; adding 0 business days is the identity, even on a
  weekend (documented decision).

## Design decisions

1. **Ambiguity is an error, not a guess.** A slash date whose day and
   month are both ≤ 12 and unequal has two plausible readings; silently
   picking one is how deadlines get missed.
2. **Ranges are inclusive** at both ends (`days_inclusive`), with
   `days_exclusive` also reported so callers can choose.
3. **Month/year arithmetic is calendar arithmetic** with month-end
   clamping, never fixed-day approximations.
4. **Errors are specific exception types** (`EmptyInputError`,
   `MalformedDateError`, `AmbiguousDateError`, `ReversedRangeError`,
   `RangeTooLargeError`, `UnknownTimezoneError`), all subclasses of
   `DateLedgerError(ValueError)`. The CLI prints them cleanly and exits 2.
5. **Deterministic relative dates:** `parse_date`/`parse_range` accept a
   `reference=` date so "next Tue" is testable without mocking the clock.

## AI-tool use (Rule R7)

The code and test suite in this repository were written by the house AI
crew (Muse) inside the December 18–21, 2026 build window, under the
direction of the Willow Rain Company LLC team. The edge-case catalogue
and the design decisions above were specified by the team first; every
part of the code and tests can be explained by the team, and the suite
was run and read back before submission.

## License

MIT — see `LICENSE`. This repository stays public at least until
January 8, 2027 (winners announcement), per the event rules.
