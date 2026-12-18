"""DATELEDGER command-line interface.

Usage:
  python -m dateledger "2026-11-23..2026-11-27"
  python -m dateledger "Nov 23-27, 2026" --business
  python -m dateledger add 2026-01-31 1mo
  python -m dateledger business-add 2026-12-18 5
  python -m dateledger hours 2026-03-08T00:00 2026-03-09T00:00 --tz America/Chicago
Errors print a clear message to stderr and exit with code 2 — never a
traceback for bad user input, never a silent guess.
"""
from __future__ import annotations

import argparse
import json
import sys

from .core import (DateLedgerError, add_business_days, add_duration,
                   elapsed_hours, parse_date, parse_range)

_SUBCOMMANDS = ("add", "business-add", "hours")
_FLAG_VALUES = ("--tz", "--style")


def _first_positional(argv):
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in _FLAG_VALUES:
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return arg
    return None


def _base_parser():
    parser = argparse.ArgumentParser(prog="dateledger", description=__doc__)
    parser.add_argument("--tz", default=None, help="IANA timezone name")
    parser.add_argument("--style", choices=["US", "EU"], default=None,
                        help="resolve ambiguous slash dates as US (M/D/Y) or EU (D/M/Y)")
    parser.add_argument("--business", action="store_true",
                        help="also report business-day count for a range")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    return parser


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    first = _first_positional(argv)
    parser = _base_parser()

    try:
        if first in _SUBCOMMANDS:
            rest = [a for a in argv if a != first]
            if first == "add":
                parser.add_argument("operands", nargs=2, metavar="OPERAND")
                args = parser.parse_args(rest)
                start = parse_date(args.operands[0], style=args.style)
                out = {"date": start.isoformat(), "duration": args.operands[1],
                       "result": add_duration(start, args.operands[1]).isoformat()}
            elif first == "business-add":
                parser.add_argument("operands", nargs=2, metavar="OPERAND")
                args = parser.parse_args(rest)
                start = parse_date(args.operands[0], style=args.style)
                try:
                    n = int(args.operands[1])
                except ValueError:
                    print(f"dateledger: error: business-day count must be an "
                          f"integer, got {args.operands[1]!r}", file=sys.stderr)
                    return 2
                out = {"date": start.isoformat(), "business_days_added": n,
                       "result": add_business_days(start, n).isoformat()}
            else:  # hours
                parser.add_argument("operands", nargs=2, metavar="OPERAND")
                args = parser.parse_args(rest)
                if not args.tz:
                    print("dateledger: error: hours requires --tz <IANA zone>",
                          file=sys.stderr)
                    return 2
                out = {"start": args.operands[0], "end": args.operands[1],
                       "tz": args.tz,
                       "elapsed_hours": elapsed_hours(args.operands[0],
                                                      args.operands[1], args.tz)}
        else:
            parser.add_argument("range", nargs="?", help="date or date range")
            args = parser.parse_args(argv)
            if args.range is None:
                parser.print_help()
                return 2
            if not args.range.strip():
                print("dateledger: error: empty date input", file=sys.stderr)
                return 2
            rng = parse_range(args.range, style=args.style)
            out = {"start": rng.start.isoformat(), "end": rng.end.isoformat(),
                   "days_inclusive": rng.days_inclusive,
                   "days_exclusive": rng.days_exclusive}
            if args.business:
                out["business_days"] = rng.business_days()
            if args.tz:
                out["tz"] = args.tz
    except DateLedgerError as exc:
        print(f"dateledger: error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(out, indent=2))
    else:
        for key, value in out.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
