"""Read side of the usage module: admin reports computed from the usage tables."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from heapq import nsmallest
import re

from flask import current_app, has_app_context
from sqlalchemy import cast, distinct, extract, func
from sqlalchemy.dialects.mssql import VARBINARY

from configs.paths import get_config
from db.database import db
from usage.models import PatientAccessLog, UsageEvent
from usage.sessions import SESSION_GAP
from utilities.permissions import KNOWN_DASHBOARDS
from utilities.service_helpers import InvalidParameter

INTERVAL_MESSAGE = "interval_dates must be two YYYY-MM-DD dates: start,end"
MAX_LIMIT = 100
DEFAULT_MAX_PERIOD_DAYS = 366
EVENT_BATCH_SIZE = 1000
MIN_DATE = date(1753, 1, 1)  # Existing SQL Server DATETIME columns, not DATETIME2.
MAX_END_DATE = date(9999, 12, 30)  # The next midnight must also be representable.
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def max_period_days():
    value = current_app.config.get("USAGE_REPORT_MAX_DAYS") if has_app_context() else None
    if value is None:
        value = get_config("Usage", "report_max_days", "USAGE_REPORT_MAX_DAYS", str(DEFAULT_MAX_PERIOD_DAYS))
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("USAGE_REPORT_MAX_DAYS must be a positive integer")
    days = int(value)
    if days < 1:
        raise ValueError("USAGE_REPORT_MAX_DAYS must be a positive integer")
    return days


def parse_period(raw):
    """
    ``interval_dates`` (``["start,end"]`` or ``["start", "end"]``) as ``(start, end_exclusive)`` datetimes.
    The end date counts as a whole day. Missing or malformed values raise InvalidParameter.
    """
    if not isinstance(raw, (list, tuple)) or not all(isinstance(v, str) for v in raw):
        raise InvalidParameter(INTERVAL_MESSAGE)
    values = [part.strip() for item in raw for part in item.split(",")]
    if len(values) != 2 or not all(ISO_DATE.fullmatch(v) for v in values):
        raise InvalidParameter(INTERVAL_MESSAGE)
    try:
        start, end = (date.fromisoformat(v) for v in values)
    except ValueError:
        raise InvalidParameter(INTERVAL_MESSAGE) from None
    if start > end:
        raise InvalidParameter("interval_dates start must not be after end")
    if start < MIN_DATE or end > MAX_END_DATE:
        raise InvalidParameter("interval_dates must be within 1753-01-01 and 9999-12-30")
    maximum = max_period_days()
    if (end - start).days + 1 > maximum:
        raise InvalidParameter(f"interval_dates must not exceed {maximum} inclusive days")
    return datetime.combine(start, datetime.min.time()), datetime.combine(end + timedelta(days=1), datetime.min.time())


def parse_limit(raw, default):
    if raw is None or raw == "":
        return default
    if isinstance(raw, bool) or not isinstance(raw, (str, int)):
        raise InvalidParameter(f"limit must be a whole number from 1 to {MAX_LIMIT}")
    if not re.fullmatch(r"[0-9]+", str(raw).strip()):
        raise InvalidParameter(f"limit must be a whole number from 1 to {MAX_LIMIT}")
    try:
        limit = int(raw)
    except ValueError:
        raise InvalidParameter(f"limit must be a whole number from 1 to {MAX_LIMIT}") from None
    if not 1 <= limit <= MAX_LIMIT:
        raise InvalidParameter(f"limit must be a whole number from 1 to {MAX_LIMIT}")
    return limit


def parse_dashboard(raw):
    if raw is not None and (not isinstance(raw, str) or raw not in KNOWN_DASHBOARDS):
        raise InvalidParameter("dashboard must be one of: " + ", ".join(sorted(KNOWN_DASHBOARDS)))
    return raw


def _query(model, period, dashboard=None):
    start, end = period
    query = model.query.filter(model.occurred_at >= start, model.occurred_at < end)
    if dashboard is not None:
        query = query.filter(model.dashboard == dashboard)
    return query


def _events(period, dashboard=None):
    """Project only session inputs and fetch in batches, ordered across batch boundaries."""
    return (_query(UsageEvent, period, dashboard)
            .with_entities(UsageEvent.user_id, UsageEvent.dashboard, UsageEvent.occurred_at)
            .order_by(UsageEvent.occurred_at, UsageEvent.id).yield_per(EVENT_BATCH_SIZE))


def _activity(period, dashboard=None):
    """One state per user/dashboard, never an event list or a list of sessions."""
    activity = {}
    for row in _events(period, dashboard):
        key = (row.user_id, row.dashboard)
        state = activity.get(key)
        if state is None:
            activity[key] = [1, row.occurred_at]
        else:
            if row.occurred_at - state[1] > SESSION_GAP:
                state[0] += 1
            state[1] = row.occurred_at
    return activity


def _text_key(column):
    # Python previously grouped exact strings. SQL Server's usual CI collation
    # would merge /lab with /Lab or distinct Clerk IDs; BIN2 preserves that contract.
    if db.session.get_bind(mapper=UsageEvent).dialect.name == "mssql":
        return column.collate("Latin1_General_100_BIN2")
    return column


def _group_keys(*columns):
    keys = [_text_key(column) for column in columns]
    if db.session.get_bind(mapper=UsageEvent).dialect.name == "mssql":
        # Even BIN2 comparisons pad strings with spaces. Keep trailing-space
        # variants distinct too, as the previous Python grouping did.
        keys.extend(func.datalength(column) for column in columns)
    return keys


def _distinct_user(column):
    if db.session.get_bind(mapper=UsageEvent).dialect.name == "mssql":
        # NVARCHAR(250) identifiers occupy at most 500 bytes, including spaces.
        return cast(column, VARBINARY(500))
    return column


def _per_user(sessions, users):
    return round(sessions / users, 2) if users else 0


def _totals(activity):
    return len({user for user, _ in activity}), sum(state[0] for state in activity.values())


def summary(period, dashboard=None):
    start, end = period
    if start - datetime.combine(MIN_DATE, datetime.min.time()) < end - start:
        raise InvalidParameter("previous period must not start before 1753-01-01")
    previous = (start - (end - start), start)
    users, sessions = _totals(_activity(period, dashboard))
    prev_users, prev_sessions = _totals(_activity(previous, dashboard))
    return {
        "active_users": users,
        "sessions": sessions,
        "sessions_per_user": _per_user(sessions, users),
        "previous": {"active_users": prev_users, "sessions": prev_sessions},
    }


def active_users_by_month(period, dashboard=None):
    year = extract("year", UsageEvent.occurred_at)
    month = extract("month", UsageEvent.occurred_at)
    name = _text_key(UsageEvent.dashboard)
    user = _distinct_user(UsageEvent.user_id)
    query = (_query(UsageEvent, period, dashboard)
             .with_entities(year.label("year"), month.label("month"), name.label("dashboard"),
                            func.count(distinct(user)).label("active_users"))
             .group_by(year, month, *_group_keys(UsageEvent.dashboard))
             .order_by(year, month, *_group_keys(UsageEvent.dashboard)))
    return [
        {"year": row.year, "month": row.month, "dashboard": row.dashboard, "active_users": row.active_users}
        for row in query.yield_per(EVENT_BATCH_SIZE)
    ]


def by_dashboard(period):
    counts = defaultdict(lambda: [0, 0])
    for (_, dashboard), (sessions, _) in _activity(period).items():
        counts[dashboard][0] += 1
        counts[dashboard][1] += sessions
    return [{"dashboard": name, "active_users": users, "sessions": sessions,
             "sessions_per_user": _per_user(sessions, users)}
            for name, (users, sessions) in sorted(counts.items())]


def _utc(moment):
    """Stored times are naive UTC; the Z tells browsers so, instead of reading them as local time."""
    return moment.isoformat() + "Z"


def top_users(period, limit, dashboard=None):
    users = {}
    for (user, name), (sessions, last) in _activity(period, dashboard).items():
        state = users.setdefault(user, [[], 0, last])
        state[0].append(name)
        state[1] += sessions
        state[2] = max(state[2], last)
    rows = ({"user_id": user, "dashboards": sorted(names), "sessions": count, "last_visit": _utc(last)}
            for user, (names, count, last) in users.items())
    return nsmallest(limit, rows, key=lambda row: (-row["sessions"], row["user_id"]))


def top_pages(period, limit, dashboard=None):
    name, page = _text_key(UsageEvent.dashboard), _text_key(UsageEvent.page)
    views = func.count()
    query = (_query(UsageEvent, period, dashboard)
             .with_entities(name.label("dashboard"), page.label("page"), views.label("views"))
             .group_by(*_group_keys(UsageEvent.dashboard, UsageEvent.page))
             .order_by(views.desc(), *_group_keys(UsageEvent.dashboard), *_group_keys(UsageEvent.page)).limit(limit))
    return [{"dashboard": row.dashboard, "page": row.page, "views": row.views}
            for row in query.yield_per(EVENT_BATCH_SIZE)]


def patient_access(period, dashboard=None):
    user, name = _text_key(PatientAccessLog.user_id), _text_key(PatientAccessLog.dashboard)
    query = (_query(PatientAccessLog, period, dashboard)
             .with_entities(user.label("user_id"), name.label("dashboard"), func.count().label("accesses"),
                            func.max(PatientAccessLog.occurred_at).label("last_access"))
             .group_by(*_group_keys(PatientAccessLog.user_id, PatientAccessLog.dashboard))
             .order_by(*_group_keys(PatientAccessLog.user_id), *_group_keys(PatientAccessLog.dashboard)))
    return [{"user_id": row.user_id, "dashboard": row.dashboard, "accesses": row.accesses,
             "last_access": _utc(row.last_access)} for row in query.yield_per(EVENT_BATCH_SIZE)]
