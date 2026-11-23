"""Synthetic, in-memory SQLite benchmark; never opens a configured SQL/Clerk connection.

python -m tools.benchmark_usage_reports --events 100000 --users 200

Compares the previous materialized summary with the batched implementation.
Reports total wall time, SELECT count and peak Python allocations, excluding
fixture creation, native driver/SQLite memory and server CPU. Not a SQL Server
performance certification. Output is synthetic and safe to include in docs.
"""
import argparse
from datetime import datetime, timedelta
import gc
import json
from time import perf_counter
import tracemalloc

from flask import Flask
from sqlalchemy import event, insert

from db.database import db
from usage.models import UsageEvent
from usage.reports import summary
from usage.sessions import derive_sessions


def _materialized_summary(period):
    """Reference algorithm used before Stage 3, including ORM materialization."""
    start, end = period
    def totals(first, last):
        rows = UsageEvent.query.filter(UsageEvent.occurred_at >= first, UsageEvent.occurred_at < last).all()
        return len({row.user_id for row in rows}), len(derive_sessions(rows))
    users, sessions = totals(start, end)
    previous_users, previous_sessions = totals(start - (end - start), start)
    return {"active_users": users, "sessions": sessions,
            "sessions_per_user": round(sessions / users, 2) if users else 0,
            "previous": {"active_users": previous_users, "sessions": previous_sessions}}


def _measure(engine, operation):
    selects = 0
    def count_selects(connection, cursor, statement, parameters, context, executemany):
        nonlocal selects
        selects += int(statement.lstrip().upper().startswith("SELECT"))
    db.session.remove()
    gc.collect()
    event.listen(engine, "before_cursor_execute", count_selects)
    tracemalloc.start()
    try:
        started = perf_counter()
        result = operation()
        elapsed = perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
        event.remove(engine, "before_cursor_execute", count_selects)
    return result, {"seconds": round(elapsed, 4), "peak_python_mib": round(peak / 1024**2, 3), "selects": selects}


def benchmark(event_count, user_count):
    if not 1 <= event_count <= 1_000_000 or not 1 <= user_count <= event_count:
        raise ValueError("Use 1..1000000 events and 1..events users")
    app = Flask(__name__)
    app.config["SQLALCHEMY_BINDS"] = {"users": "sqlite:///:memory:"}
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    origin = datetime(2026, 1, 1)
    period = (origin, datetime(2027, 1, 1))
    with app.app_context():
        engine = db.engines["users"]
        try:
            UsageEvent.__table__.create(engine)
            with engine.begin() as connection:
                for offset in range(0, event_count, 1000):
                    connection.execute(insert(UsageEvent.__table__), [
                        {"user_id": f"synthetic-{i % user_count}", "dashboard": ("vl", "eid", "tb")[i % 3],
                         "page": f"/page/{i % 17}",
                         "occurred_at": origin + timedelta(days=i // 10000, minutes=(i % 10000) // 200)}
                        for i in range(offset, min(offset + 1000, event_count))])
            streamed, streamed_metrics = _measure(engine, lambda: summary(period))
            baseline, baseline_metrics = _measure(engine, lambda: _materialized_summary(period))
            if streamed != baseline:
                raise AssertionError("Summary differs from the established algorithm")
            return {"events": event_count, "users": user_count, "equal": True, "totals": streamed,
                    "materialized_reference": baseline_metrics, "batched": streamed_metrics}
        finally:
            db.session.remove()
            engine.dispose()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--events", type=int, default=100000)
    parser.add_argument("--users", type=int, default=200)
    args = parser.parse_args(argv)
    if not 1 <= args.events <= 1_000_000 or not 1 <= args.users <= args.events:
        parser.error("Use 1..1000000 events and 1..events users")
    print(json.dumps(benchmark(args.events, args.users), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
