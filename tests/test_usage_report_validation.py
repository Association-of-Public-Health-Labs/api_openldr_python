"""HTTP bounds and exact usage totals; SQLite and locally signed Clerk JWTs."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Query

from configs import paths
from db.database import db
from tests.test_token_verification import ISSUER, make_jwks
from tests.test_usage_reports import REPORTS, RANGE, bearer, seed
from usage import reports
from usage.models import AdminAuditLog, PatientAccessLog, UsageEvent
from usage.sessions import derive_sessions
from utilities import token_verification as tv


@pytest.fixture(autouse=True)
def isolated_usage(app, monkeypatch, persisted_user):
    persisted_user(user_id="user_abc")
    monkeypatch.setattr(paths, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(paths, "CLERK_AUTHORIZED_PARTIES", None)
    monkeypatch.setattr(tv, "_clerk_jwks", tv.JwksCache(make_jwks))
    monkeypatch.setenv("USAGE_REPORT_MAX_DAYS", "366")
    with app.app_context():
        for model in (UsageEvent, PatientAccessLog, AdminAuditLog):
            model.query.delete()
        db.session.commit()


def get(client, report, period=RANGE, **filters):
    return client.get(f"/usage/{report}/", headers=bearer(),
                      query_string={"interval_dates": period, **filters})


@pytest.mark.parametrize("report", REPORTS)
@pytest.mark.parametrize("period", [
    "9999-12-31,9999-12-31", "0001-01-01,0001-01-01", "1752-12-31,1753-01-01",
    "2026-11-30,2026-11-01", "2026-02-29,2026-03-01", "20261101,20261130",
    "2026-W45-1,2026-W45-2", "2026-11-01,,2026-11-30", "2026-11-01,2026-11-30,",
    "2024-01-01,2025-01-01",
])
def test_invalid_dates_never_reach_a_report_query(client, report, period):
    with patch.object(reports, report) as execute:
        response = get(client, report, period)
    assert response.status_code == 400
    assert response.get_json()["code"] == 400
    execute.assert_not_called()


def test_summary_previous_period_must_fit_sql_datetime_before_any_query(client):
    with patch.object(reports, "_events", side_effect=AssertionError("query must not run")):
        response = get(client, "summary", "1753-01-01,1753-01-01")
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


@pytest.mark.parametrize("report", REPORTS)
@pytest.mark.parametrize("period", ["2024-01-01,2024-12-31", "9999-12-30,9999-12-30"])
def test_inclusive_leap_year_and_last_supported_day_are_valid(client, report, period):
    assert get(client, report, period).status_code == 200


def test_sql_minimum_supported_for_reports_without_a_previous_period(client):
    assert get(client, "top_pages", "1753-01-01,1753-01-01").status_code == 200
    assert get(client, "summary", "1753-01-02,1753-01-02").status_code == 200


def test_period_limit_environment_and_app_override(app, client, monkeypatch):
    monkeypatch.setenv("USAGE_REPORT_MAX_DAYS", "30")
    assert get(client, "top_pages", "2026-01-01,2026-01-30").status_code == 200
    assert get(client, "top_pages", "2026-01-01,2026-01-31").status_code == 400
    monkeypatch.setitem(app.config, "USAGE_REPORT_MAX_DAYS", 31)
    assert get(client, "top_pages", "2026-01-01,2026-01-31").status_code == 200


def test_period_limit_uses_ini_when_environment_is_absent(app, client, monkeypatch):
    import configparser
    config = configparser.ConfigParser()
    config.read_dict({"Usage": {"report_max_days": "10"}})
    monkeypatch.setattr(paths, "config", config)
    monkeypatch.delenv("USAGE_REPORT_MAX_DAYS")
    assert get(client, "top_pages", "2026-01-01,2026-01-10").status_code == 200
    assert get(client, "top_pages", "2026-01-01,2026-01-11").status_code == 400
    monkeypatch.setenv("USAGE_REPORT_MAX_DAYS", "11")
    assert get(client, "top_pages", "2026-01-01,2026-01-11").status_code == 200


@pytest.mark.parametrize("value", ["0", "-1", "bad", "1.5", True])
def test_invalid_limit_configuration_is_generic_500(app, client, monkeypatch, value):
    monkeypatch.setitem(app.config, "USAGE_REPORT_MAX_DAYS", value)
    response = get(client, "top_pages")
    assert response.status_code == 500
    assert response.get_json() == {"status": "error", "code": 500, "message": "An error occurred"}


@pytest.mark.parametrize("report", REPORTS)
@pytest.mark.parametrize("dashboard", ["bogus", "VL", "", "epts", ["vl", "tb"]])
def test_invalid_or_repeated_dashboard_is_400(client, report, dashboard):
    with patch.object(reports, report) as execute:
        response = get(client, report, dashboard=dashboard)
    assert response.status_code == 400
    execute.assert_not_called()


@pytest.mark.parametrize("report", ["active_users_by_month", "by_dashboard"])
def test_grouped_reports_do_not_silently_ignore_a_dashboard_filter(client, report):
    assert get(client, report, dashboard="vl").status_code == 400


@pytest.mark.parametrize("report", ["summary", "patient_access", "top_users", "top_pages"])
@pytest.mark.parametrize("dashboard", ["vl", "eid", "tb"])
def test_known_dashboard_filters_are_accepted(client, report, dashboard):
    assert get(client, report, dashboard=dashboard).status_code == 200


@pytest.mark.parametrize("report", ["top_users", "top_pages"])
@pytest.mark.parametrize("limit", ["nope", "0", "101", "1.0", "1_0", ["1", "2"]])
def test_bad_or_repeated_ranking_limits_are_400(client, report, limit):
    assert get(client, report, limit=limit).status_code == 400


@pytest.mark.parametrize("report", ["summary", "active_users_by_month", "by_dashboard", "patient_access"])
def test_other_reports_do_not_silently_ignore_limit(client, report):
    assert get(client, report, limit="1").status_code == 400


def reference(events, accesses, report, dashboard=None, limit=100):
    """Independent in-memory oracle using the established session implementation."""
    rows = [SimpleNamespace(user_id=u, dashboard=d, page=p, occurred_at=t)
            for u, d, p, t in events if dashboard is None or d == dashboard]
    sessions = derive_sessions(rows)
    if report == "summary":
        users = len({e.user_id for e in rows})
        return {"active_users": users, "sessions": len(sessions),
                "sessions_per_user": round(len(sessions) / users, 2) if users else 0,
                "previous": {"active_users": 0, "sessions": 0}}
    if report == "by_dashboard":
        result = []
        for d in sorted({e.dashboard for e in rows}):
            users = len({e.user_id for e in rows if e.dashboard == d})
            count = sum(s.dashboard == d for s in sessions)
            result.append({"dashboard": d, "active_users": users, "sessions": count,
                           "sessions_per_user": round(count / users, 2)})
        return result
    if report == "active_users_by_month":
        groups = defaultdict(set)
        for e in rows:
            groups[(e.occurred_at.year, e.occurred_at.month, e.dashboard)].add(e.user_id)
        return [{"year": y, "month": m, "dashboard": d, "active_users": len(ids)}
                for (y, m, d), ids in sorted(groups.items())]
    if report == "top_users":
        counts = Counter(s.user_id for s in sessions)
        result = [{"user_id": u, "dashboards": sorted({e.dashboard for e in rows if e.user_id == u}),
                   "sessions": n, "last_visit": max(e.occurred_at for e in rows if e.user_id == u).isoformat() + "Z"}
                  for u, n in counts.items()]
        return sorted(result, key=lambda r: (-r["sessions"], r["user_id"]))[:limit]
    if report == "top_pages":
        counts = Counter((e.dashboard, e.page) for e in rows)
        result = [{"dashboard": d, "page": p, "views": n} for (d, p), n in counts.items()]
        return sorted(result, key=lambda r: (-r["views"], r["dashboard"], r["page"]))[:limit]
    groups = defaultdict(list)
    for u, d, _, t in accesses:
        if dashboard is None or d == dashboard:
            groups[(u, d)].append(t)
    return [{"user_id": u, "dashboard": d, "accesses": len(times), "last_access": max(times).isoformat() + "Z"}
            for (u, d), times in sorted(groups.items())]


def test_all_reports_match_reference_on_larger_unsorted_sample(app, client, monkeypatch):
    origin = datetime(2026, 1, 1)
    # Insertion order is reversed; equal times, 30/31-minute gaps, case distinctions,
    # multiple months and users without active local accounts must retain their totals.
    events = [(f"u{i % 41}" if i % 41 else "U0", ("vl", "eid", "tb")[i % 3],
               ("/lab", "/Lab", "/map", "/área")[i % 4],
               origin + timedelta(minutes=(i // 5) * 60 + (i % 5 == 0))) for i in range(6000)]
    events += [("u0", "vl", "/lab", origin), ("U0", "vl", "/lab", origin)]
    events += [("u0 ", "vl", "/lab ", origin)]
    accesses = [(u, d, 99, t) for u, d, _, t in events[::4]]
    seed(app, reversed(events), reversed(accesses))
    # No report may fetch all source events as ORM instances.
    monkeypatch.setattr(Query, "all", lambda *a, **k: pytest.fail("unbounded Query.all"))
    for name in REPORTS:
        filters = {"limit": "100"} if name in {"top_users", "top_pages"} else {}
        response = get(client, name, "2026-01-01,2026-02-28", **filters)
        assert response.status_code == 200, response.data
        assert response.get_json() == reference(events, accesses, name)
        if name in {"summary", "top_users", "top_pages", "patient_access"}:
            for dashboard in ("vl", "eid", "tb"):
                filtered = get(client, name, "2026-01-01,2026-02-28", dashboard=dashboard, **filters)
                assert filtered.status_code == 200
                assert filtered.get_json() == reference(events, accesses, name, dashboard)


def test_session_continuity_across_fetch_batches_and_exact_gap(app, client):
    origin = datetime(2026, 11, 1)
    # First user crosses the default 1000-row batch; timestamp ties are deterministic.
    rows = [("u", "vl", "/lab", origin)] * 1001
    rows += [("u", "vl", "/lab", origin + timedelta(minutes=30)),
             ("u", "vl", "/lab", origin + timedelta(minutes=61)),
             ("u", "tb", "/lab", origin + timedelta(minutes=30))]
    seed(app, rows)
    body = get(client, "summary").get_json()
    assert body["active_users"] == 1 and body["sessions"] == 3


def test_summary_current_and_previous_sessions_are_independent(app, client):
    seed(app, [("u", "vl", "/a", datetime(2026, 10, 31, 23, 50)),
               ("u", "vl", "/a", datetime(2026, 11, 1, 0, 5))])
    body = get(client, "summary", "2026-11-01,2026-11-01").get_json()
    assert body["sessions"] == 1 and body["previous"]["sessions"] == 1


def test_invalid_filters_still_require_authentication_and_admin(client):
    url = "/usage/top_users/?interval_dates=bad&dashboard=bad&limit=bad"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=bearer(admin=False)).status_code == 403


def test_grouping_queries_compile_for_sql_server_2014(app, monkeypatch):
    from sqlalchemy.dialects import mssql
    statements = []
    def capture(query):
        statements.append(str(query.statement.compile(dialect=mssql.dialect())))
        return iter(())
    monkeypatch.setattr(Query, "__iter__", capture)
    with app.app_context():
        # Select the SQL Server case-sensitive grouping expression without a real engine.
        monkeypatch.setattr(db.session, "get_bind", lambda *a, **k: SimpleNamespace(dialect=SimpleNamespace(name="mssql")))
        period = (datetime(2026, 11, 1), datetime(2026, 12, 1))
        reports.active_users_by_month(period)
        reports.top_pages(period, 5)
        reports.patient_access(period)
    sql = "\n".join(statements)
    assert "DATEPART" in sql and "GROUP BY" in sql and "TOP" in sql
    assert "Latin1_General_100_BIN2" in sql and "datalength" in sql.lower()
    assert "VARBINARY(500)" in sql
    assert "LIMIT" not in sql and "date_trunc" not in sql


@pytest.mark.parametrize("report", REPORTS)
@pytest.mark.parametrize("kind", ["runtime", "statement", "unprintable"])
def test_report_failures_never_log_sql_or_private_parameters(client, caplog, capsys, report, kind):
    from tests.test_patient_log_privacy import failure, assert_private_output, GENERIC_ERROR
    with patch.object(reports, report, side_effect=failure(kind)):
        response = get(client, report)
    assert response.status_code == 500
    assert response.get_json() == GENERIC_ERROR
    assert_private_output(caplog, capsys)


@pytest.mark.parametrize("kind", ["runtime", "statement", "unprintable"])
@pytest.mark.parametrize("operation", ["page_view", "patient_access", "admin_audit"])
def test_write_failures_roll_back_with_the_required_http_contract(
        app, client, caplog, capsys, kind, operation):
    from tests.test_patient_log_privacy import failure, assert_private_output, GENERIC_ERROR, DETAIL
    from usage.service import log_patient_access
    def fail_commit():
        raise failure(kind)
    with patch.object(db.session, "commit", side_effect=fail_commit):
        if operation == "page_view":
            response = client.post("/usage/events", headers=bearer(), json={"dashboard": "vl", "page": "/lab"})
            assert response.status_code == 204
            model = UsageEvent
        elif operation == "patient_access":
            with app.app_context():
                log_patient_access("user_abc", "/hiv/vl/patients/by_name/?name=" + DETAIL, 1)
            model = PatientAccessLog
        else:
            response = client.post("/admin/audit", headers=bearer(),
                                   json={"action": "update_permissions", "target_user_id": "synthetic", "changes": DETAIL})
            assert response.status_code == 500 and response.get_json() == GENERIC_ERROR
            model = AdminAuditLog
    with app.app_context():
        assert model.query.count() == 0
    assert any(record.levelname == "ERROR" for record in caplog.records)
    assert_private_output(caplog, capsys)


def test_patient_logging_helper_failure_keeps_response_and_private_logs(client, caplog, capsys):
    from tests.test_patient_log_privacy import failure, assert_private_output
    with patch("hiv.vl.controllers.vl_controller_patients.get_patients_by_name_service", return_value=[{"id": 1}]), \
            patch("usage.service.log_patient_access", side_effect=failure("statement")):
        response = client.get("/hiv/vl/patients/by_name/", headers=bearer(), query_string={"name": "synthetic"})
    assert response.status_code == 200 and response.get_json() == [{"id": 1}]
    assert_private_output(caplog, capsys)
