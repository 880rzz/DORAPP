"""Shared date policy: retain event records; filter only upcoming views."""
from datetime import datetime, time, timezone
import re

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DATETIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?", re.I)


def instant(value, *, end_of_day=False):
    if not isinstance(value, str) or not (_DATE.fullmatch(value) or _DATETIME.fullmatch(value)):
        return None
    try:
        dt = datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
        if _DATE.fullmatch(value) and end_of_day:
            dt = datetime.combine(dt.date(), time.max)
        # Compare undifferentiated dates in UTC; never display this as a verified zone.
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def cutoff(start, end=None):
    return instant(end, end_of_day=True) or instant(start, end_of_day=True)


def upcoming(start, end=None, *, now=None):
    last = cutoff(start, end)
    return last is not None and last >= (now if now is not None else datetime.now(timezone.utc))


def archived(start, end=None, *, now=None):
    last = cutoff(start, end)
    return last is not None and last < (now if now is not None else datetime.now(timezone.utc))
