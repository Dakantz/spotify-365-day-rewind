"""Time-zone helpers shared by the statistics services.

``plays.time`` is stored as naive UTC. Day/hour bucketing happens in the viewer's IANA time zone:
in SQL via ``timezone(tz, timezone('UTC', time))`` (= ``time AT TIME ZONE 'UTC' AT TIME ZONE tz``),
in Python via :mod:`zoneinfo`.
"""

from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import ColumnElement, func


class InvalidTimezone(ValueError):
    pass


@lru_cache(maxsize=256)
def zone(tz: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise InvalidTimezone(tz) from e


def local_sql(col: ColumnElement[datetime], tz: str) -> ColumnElement[datetime]:
    """Naive UTC column -> naive local wall-clock time in ``tz`` (tz is a bound parameter)."""
    return func.timezone(tz, func.timezone("UTC", col))


def to_local(dt: datetime, tz: str) -> datetime:
    """Naive UTC -> naive local wall-clock time."""
    return dt.replace(tzinfo=UTC).astimezone(zone(tz)).replace(tzinfo=None)


def local_midnight_utc(day: date, tz: str) -> datetime:
    """Start of the local calendar ``day`` in ``tz`` as naive UTC."""
    return datetime.combine(day, time(), zone(tz)).astimezone(UTC).replace(tzinfo=None)


def year_bounds(year: int, tz: str) -> tuple[datetime, datetime]:
    """``[Jan 1 year, Jan 1 year+1)`` in local time ``tz``, as naive UTC."""
    return local_midnight_utc(date(year, 1, 1), tz), local_midnight_utc(date(year + 1, 1, 1), tz)


def naive_utc(dt: datetime) -> datetime:
    """Aware -> naive UTC; naive values are assumed to be UTC already."""
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def today(tz: str) -> date:
    return datetime.now(zone(tz)).date()


def days_between(start: date, end: date) -> int:
    """Inclusive number of days from ``start`` to ``end``."""
    return (end - start).days + 1


ONE_US = timedelta(microseconds=1)
