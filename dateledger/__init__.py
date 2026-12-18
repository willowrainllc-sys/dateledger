"""DATELEDGER — date-range and deadline arithmetic that fails loudly."""
from .core import (
    AmbiguousDateError, DateLedgerError, DateRange, EmptyInputError,
    MalformedDateError, RangeTooLargeError, ReversedRangeError,
    UnknownTimezoneError, add_business_days, add_duration, add_months,
    elapsed_hours, get_tz, local_midnight, parse_date, parse_range,
)

__version__ = "0.1.0"
__all__ = [
    "AmbiguousDateError", "DateLedgerError", "DateRange", "EmptyInputError",
    "MalformedDateError", "RangeTooLargeError", "ReversedRangeError",
    "UnknownTimezoneError", "add_business_days", "add_duration", "add_months",
    "elapsed_hours", "get_tz", "local_midnight", "parse_date", "parse_range",
]
