"""Opt-in SQL Server 2014 integration. No application credentials or create_all.

All application writes join one externally owned transaction. Session commits
exercise SQL statements without committing the outer fixture; cleanup rolls
back schema and data. Clinical services and Clerk keys are synthetic.
"""
from datetime import datetime, timedelta
import json
from pathlib import Path
from unittest.mock import patch

import bcrypt
import pyodbc
from flask import Flask
from flask_jwt_extended import JWTManager
from flask_restful import Api
import pytest
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from db.database import db
from tests.test_user_deactivation_migration import (
    MIGRATION, _batches, _sandbox_script, sqlserver_sandbox,
)
from tools.sqlserver_test_target import configured_target, inspect_target

USAGE_MIGRATION = Path(__file__).resolve().parents[1] / "tools/sql/2026-11-05-usage-tables.sql"
REPORT = "/hiv/vl/summary/tat_by_month/"
REPORT_SERVICE = "hiv.vl.controllers.vl_controller_summary.tat_service_by_month"
PASSWORD = "synthetic-sqlserver-password"
BASE_ACCOUNTS = """
CREATE TABLE dbo.openldr_api_user_users (
    id INT IDENTITY(1,1) NOT NULL UNIQUE,
    user_id NVARCHAR(50) NOT NULL PRIMARY KEY,
    user_name NVARCHAR(250) NOT NULL,
    first_name NVARCHAR(250) NOT NULL,
    last_name NVARCHAR(250) NOT NULL,
    password NVARCHAR(250) NOT NULL,
    start_date DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    role NVARCHAR(50) NOT NULL,
    email NVARCHAR(250) NULL,
    last_login DATETIME NULL
);
CREATE TABLE dbo.openldr_api_user_logs (
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    user_id NVARCHAR(50) NOT NULL REFERENCES dbo.openldr_api_user_users(user_id),
    log_id NVARCHAR(250) NOT NULL UNIQUE,
    log_date DATETIME NOT NULL,
    log_type NVARCHAR(50) NOT NULL,
    log_details NVARCHAR(MAX) NOT NULL
);
"""


@pytest.fixture
def sqlserver_api(monkeypatch):
    try:
        target = configured_target()
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)
    if target is None:
        pytest.skip("SQL Server 2014 target not configured; real integration remains pending")
    from auth.routes import authentication_routes
    from hiv.vl.routes import vl_routes
    from usage.routes import usage_routes
    from configs import paths
    from tests.test_token_verification import ISSUER, make_jwks
    from tests.test_webhook_verification import SECRET
    from utilities import token_verification as tv

    app = Flask(__name__)
    app.config.update(TESTING=True, SECRET_KEY="synthetic-sqlserver-test-key",
                      JWT_SECRET_KEY="synthetic-jwt-sqlserver-key-at-least-32-bytes",
                      SQLALCHEMY_BINDS={"users": {
                          "url": URL.create("mssql+pyodbc", query={"odbc_connect": target.connection_string}),
                          "poolclass": NullPool, "hide_parameters": True,
                          "connect_args": {"timeout": 5},
                      }}, SQLALCHEMY_TRACK_MODIFICATIONS=False, REPORT_CACHE_ENABLED=False)
    JWTManager(app)
    db.init_app(app)
    api = Api(app)
    for register in (authentication_routes, vl_routes, usage_routes):
        register(api)
    monkeypatch.setattr(paths, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(paths, "CLERK_AUTHORIZED_PARTIES", None)
    monkeypatch.setattr(paths, "CLERK_WEBHOOK_SECRET_KEY", SECRET)
    monkeypatch.setattr(paths, "API_SERVICE_ACCOUNTS", "sqlserver-service")
    monkeypatch.setattr(tv, "_clerk_jwks", tv.JwksCache(make_jwks))
    def no_http(*args, **kwargs):
        raise AssertionError("Real Clerk/clinical HTTP is forbidden in SQL integration")
    monkeypatch.setattr("requests.sessions.Session.request", no_http)

    with app.app_context():
        engine = db.engines["users"]
        connection = transaction = None
        factory_options = db.session.session_factory.kw.copy()
        try:
            try:
                connection = engine.connect()
                connection.connection.dbapi_connection.timeout = 10
                inspect_target(connection.connection.dbapi_connection, target, require_2014=True)
            except ValueError as exc:
                pytest.fail(str(exc), pytrace=False)
            except (SQLAlchemyError, pyodbc.Error):
                pytest.fail("Could not open the explicit SQL Server 2014 test target", pytrace=False)
            connection.rollback()
            transaction = connection.begin()
            connection.exec_driver_sql("IF @@TRANCOUNT = 0 BEGIN TRANSACTION;")
            connection.exec_driver_sql(BASE_ACCOUNTS)
            for script in (MIGRATION, USAGE_MIGRATION):
                for batch in _batches(_sandbox_script(script, target.database)):
                    result = connection.exec_driver_sql(batch)
                    result.close()
            # A new API connection does not inherit the migration client's SETs.
            connection.exec_driver_sql("SET NOCOUNT OFF; SET XACT_ABORT OFF;")
            db.engines["users"] = connection
            db.session.configure(join_transaction_mode="rollback_only")
            app.sqlserver_connection = connection
            app.sqlserver_database = target.database
            yield app
        finally:
            db.session.remove()
            db.engines["users"] = engine
            db.session.session_factory.kw.clear()
            db.session.session_factory.kw.update(factory_options)
            try:
                if transaction is not None and transaction.is_active:
                    transaction.rollback()
            finally:
                if connection is not None:
                    connection.close()
                engine.dispose()


def clerk_headers(user_id, **capabilities):
    from tests.test_token_verification import make_clerk_token
    claim = {"dashboards": ["vl", "eid", "tb"], "patientData": False, "admin": False, **capabilities}
    return {"Authorization": "Bearer " + make_clerk_token(sub=user_id, openldr=claim)}


def add_account(user_id, role="global", *, username=None):
    from auth.user_model import User
    now = datetime(2026, 1, 1)
    db.session.add(User(user_id=user_id, user_name=username or user_id, first_name="João", last_name="São Tomé",
                        role=role, email=user_id + "@example.test", password=bcrypt.hashpw(
                            PASSWORD.encode(), bcrypt.gensalt(4)).decode(), start_date=now, updated_at=now))
    db.session.commit()


@pytest.mark.parametrize("enforced", [False, True])
def test_sqlserver_auth_deactivation_jwts_history_and_control(sqlserver_api, enforced):
    from auth.user_model import User, UserLogs
    from tests.test_clerk_webhook import signed_post
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = enforced
    for user_id, role in (("sql-admin", "Admin"), ("sql-target", "vl"), ("sql-control", "global")):
        add_account(user_id, role)
    add_account("svc-sqlserver-service", username="sqlserver-service")
    db.session.add(UserLogs(user_id="sql-target", log_id="sql-history", log_date=datetime(2025, 1, 1),
                            log_type="history", log_details='{"event":"histórico de João"}'))
    db.session.commit()
    client = app.test_client()
    target_headers = clerk_headers("sql-target")
    with patch(REPORT_SERVICE, return_value=[]):
        assert client.get(REPORT, headers=target_headers).status_code == 200
        login = client.post("/auth/login", json={"username": "sql-target", "password": PASSWORD})
        assert login.status_code == (401 if enforced else 200)
        api_headers = None if enforced else {"Authorization": "Bearer " + login.get_json()["token"]}
        if api_headers:
            assert client.get(REPORT, headers=api_headers).status_code == 200
        service = client.post("/auth/login", json={"username": "sqlserver-service", "password": PASSWORD})
        assert service.status_code == 200
        service_headers = {"Authorization": "Bearer " + service.get_json()["token"]}
        assert client.get(REPORT, headers=service_headers).status_code == 200
        assert client.get("/hiv/vl/patients/by_name/", headers=service_headers).status_code == 403
        if enforced:
            remove = lambda: signed_post(client, {"type": "user.deleted", "data": {"id": "sql-target"}})
            assert client.delete("/auth/delete", headers=clerk_headers("sql-admin", admin=True),
                                 json={"user_id": "sql-target"}).status_code == 410
        else:
            # Legacy account management uses Flask-JWT local login tokens;
            # Clerk RS256 tokens authenticate the separate reporting pipeline.
            control_login = client.post("/auth/login", json={"username": "sql-control", "password": PASSWORD})
            admin_login = client.post("/auth/login", json={"username": "sql-admin", "password": PASSWORD})
            assert control_login.status_code == admin_login.status_code == 200
            control_headers = {"Authorization": "Bearer " + control_login.get_json()["token"]}
            admin_headers = {"Authorization": "Bearer " + admin_login.get_json()["token"]}
            assert client.delete("/auth/delete", headers=control_headers,
                                 json={"user_id": "sql-target"}).status_code == 403
            remove = lambda: client.delete("/auth/delete", headers=admin_headers,
                                           json={"user_id": "sql-target"})
        first = remove()
        assert first.status_code == 200, first.data
        row = db.session.get(User, "sql-target")
        first_timestamp = row.updated_at
        assert row.is_active is False and row.first_name == "João"
        assert remove().status_code == 200
        assert client.get(REPORT, headers=target_headers).status_code == 401
        if api_headers:
            assert client.get(REPORT, headers=api_headers).status_code == 401
        assert client.post("/auth/login", json={"username": "sql-target", "password": PASSWORD}).status_code == 401
        assert client.get(REPORT, headers=clerk_headers("sql-control")).status_code == 200
        if not enforced:
            control_login = client.post("/auth/login", json={"username": "sql-control", "password": PASSWORD})
            assert control_login.status_code == 200
            assert client.get(REPORT, headers={
                "Authorization": "Bearer " + control_login.get_json()["token"],
            }).status_code == 200
        db.session.expire_all()
        assert db.session.get(User, "sql-target").updated_at == first_timestamp
        assert User.query.filter_by(user_id="sql-target").count() == 1
        assert UserLogs.query.filter_by(log_id="sql-history").one().log_details == '{"event":"histórico de João"}'
        audit = UserLogs.query.filter_by(user_id="sql-target", log_type="user_deactivated").one()
        details = json.loads(audit.log_details)
        assert details["actor_id"] == ("clerk" if enforced else "sql-admin")
        assert details["target_user_id"] == "sql-target" and audit.log_date == first_timestamp
        # DATETIME rounds to ~3.33 ms; JSON retains the original Python precision.
        assert abs((datetime.fromisoformat(details["deactivated_at"]) - first_timestamp).total_seconds()) < 0.004
        for script in (MIGRATION, USAGE_MIGRATION):
            for batch in _batches(_sandbox_script(script, app.sqlserver_database)):
                app.sqlserver_connection.exec_driver_sql(batch).close()
        db.session.expire_all()
        assert db.session.get(User, "sql-target").updated_at == first_timestamp
        assert db.session.get(User, "sql-target").is_active is False
        assert UserLogs.query.filter_by(user_id="sql-target", log_type="user_deactivated").count() == 1
        assert UserLogs.query.filter_by(log_id="sql-history").count() == 1


def test_sqlserver_usage_reports_unicode_groups_batches_and_audit(sqlserver_api):
    from usage.models import UsageEvent, PatientAccessLog, AdminAuditLog
    from tests.test_usage_reports import REPORTS
    from tests.test_usage_report_validation import reference
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = True
    add_account("sql-admin", "Admin")
    origin = datetime(2026, 11, 1)
    events = [("u", "vl", "/lab", origin)] * 1001
    events += [("u", "vl", "/Lab", origin + timedelta(minutes=30)),
               ("u", "vl", "/lab ", origin + timedelta(minutes=61)),
               ("U", "vl", "/João", origin), ("u ", "tb", "/São Tomé", origin)]
    accesses = [("u", "vl", 5, origin), ("U", "vl", 7, origin), ("u ", "tb", 1, origin)]
    db.session.add_all([UsageEvent(user_id=u, dashboard=d, page=p, occurred_at=t) for u, d, p, t in reversed(events)])
    db.session.add_all([PatientAccessLog(user_id=u, dashboard=d, endpoint="/hiv/vl/patients/by_name/",
                                       row_count=n, occurred_at=t) for u, d, n, t in accesses])
    db.session.commit()
    client, headers = app.test_client(), clerk_headers("sql-admin", admin=True)
    for name in REPORTS:
        filters = {"limit": "100"} if name.startswith("top_") else {}
        response = client.get(f"/usage/{name}/", headers=headers,
                              query_string={"interval_dates": "2026-11-01,2026-11-30", **filters})
        assert response.status_code == 200, response.data
        assert response.get_json() == reference(events, accesses, name)
    response = client.post("/admin/audit", headers=headers,
                           json={"action": "update_permissions", "target_user_id": "u", "changes": {"nota": "João, São Tomé"}})
    assert response.status_code == 201
    assert json.loads(AdminAuditLog.query.one().changes) == {"nota": "João, São Tomé"}


def test_sqlserver_usage_migration_reapplication_and_defaults(sqlserver_sandbox):
    sql = sqlserver_sandbox
    sql.apply(USAGE_MIGRATION)
    sql.execute("INSERT dbo.openldr_usage_events (user_id, dashboard, page) VALUES (?, ?, ?);",
                ("synthetic", "vl", "/João/São Tomé"))
    sql.execute("INSERT dbo.openldr_admin_audit_log (actor_user_id, action, changes) VALUES (?, ?, ?);",
                ("synthetic", "update", '{"nota":"São Tomé"}'))
    sql.execute("INSERT dbo.openldr_patient_access_log (user_id, dashboard, endpoint, row_count) VALUES (?, ?, ?, ?);",
                ("synthetic", "vl", "/pacientes/João", 7))
    original = tuple(sql.execute("SELECT id, user_id, page, occurred_at FROM dbo.openldr_usage_events;").fetchone())
    original_access = tuple(sql.execute("SELECT id, endpoint, row_count, occurred_at FROM dbo.openldr_patient_access_log;").fetchone())
    assert original[2] == "/João/São Tomé" and isinstance(original[3], datetime)
    sql.apply(USAGE_MIGRATION)
    assert tuple(sql.execute("SELECT id, user_id, page, occurred_at FROM dbo.openldr_usage_events;").fetchone()) == original
    assert sql.scalar("SELECT changes FROM dbo.openldr_admin_audit_log;") == '{"nota":"São Tomé"}'
    assert tuple(sql.execute("SELECT id, endpoint, row_count, occurred_at FROM dbo.openldr_patient_access_log;").fetchone()) == original_access
    sql.execute("INSERT dbo.openldr_usage_events (user_id, dashboard, page) VALUES (N'next', N'tb', N'/next');")
    assert sql.scalar("SELECT MAX(id) FROM dbo.openldr_usage_events;") == original[0] + 1


@pytest.mark.parametrize("drift", [
    "ALTER TABLE dbo.openldr_usage_events ALTER COLUMN page NVARCHAR(249) NOT NULL;",
    "ALTER TABLE dbo.openldr_usage_events DROP CONSTRAINT DF_openldr_usage_events_occurred_at;",
    "DROP INDEX IX_openldr_usage_events_occurred_dashboard ON dbo.openldr_usage_events; "
    "CREATE INDEX IX_openldr_usage_events_occurred_dashboard ON dbo.openldr_usage_events(dashboard, occurred_at);",
])
def test_sqlserver_usage_migration_rejects_drift_without_repairs(sqlserver_sandbox, drift):
    import pyodbc
    sql = sqlserver_sandbox
    sql.apply(USAGE_MIGRATION)
    sql.execute(drift)
    with pytest.raises(pyodbc.Error):
        sql.apply(USAGE_MIGRATION)
    assert sql.scalar("SELECT @@TRANCOUNT;") == 0
    assert sql.scalar("SELECT OBJECT_ID(N'dbo.openldr_usage_events', N'U');") is None


def test_sqlserver_usage_migration_refuses_wrong_target(sqlserver_sandbox):
    import pyodbc
    sql = sqlserver_sandbox
    script = _sandbox_script(USAGE_MIGRATION, sql.database).replace(
        f"DB_NAME() <> N'{sql.database}'", "DB_NAME() <> N'Utils'", 1)
    with pytest.raises(pyodbc.Error):
        for batch in _batches(script):
            sql.execute(batch)
    assert sql.scalar("SELECT OBJECT_ID(N'dbo.openldr_usage_events', N'U');") is None


@pytest.mark.parametrize("fail_twice", [False, True])
def test_sqlserver_read_retry_uses_new_connection_and_stops_after_two(sqlserver_api, fail_twice):
    """Close only an owned SELECT-1 probe, mark its invalidation, use real ODBC on retry.

    Controlled fault injection, not a test of the production tunnel/network.
    No server KILL, clinical tables or other sessions are involved.
    """
    from sqlalchemy import event
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = True
    add_account("sql-admin", "Admin")
    engine = app.sqlserver_connection.engine
    attempts = []
    def recognize_owned_close(context):
        if context.connection.info.pop("owned_probe_closed", False):
            context.is_disconnect = True
    def read_probe(arguments):
        attempts.append(1)
        with engine.connect() as probe:
            assert probe.exec_driver_sql("SELECT DB_NAME();").scalar() == app.sqlserver_database
            if len(attempts) == 1 or fail_twice:
                probe.info["owned_probe_closed"] = True
                probe.connection.dbapi_connection.close()
            return [{"value": probe.exec_driver_sql("SELECT 1;").scalar()}]
    event.listen(engine, "handle_error", recognize_owned_close)
    try:
        with patch(REPORT_SERVICE, side_effect=read_probe):
            response = app.test_client().get(REPORT, headers=clerk_headers("sql-admin"))
        assert len(attempts) == 2
        if fail_twice:
            assert response.status_code == 500
            assert response.get_json() == {"status": "error", "code": 500, "message": "An error occurred"}
        else:
            assert response.status_code == 200 and response.get_json() == [{"value": 1}]
    finally:
        event.remove(engine, "handle_error", recognize_owned_close)


def test_sqlserver_report_volume_and_actual_execution_plan(sqlserver_api, record_property):
    import gc
    from time import perf_counter
    import tracemalloc
    import xml.etree.ElementTree as ET
    from sqlalchemy import event, insert
    from usage.models import UsageEvent
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = True
    add_account("sql-admin", "Admin")
    origin = datetime(2026, 11, 1)
    connection = app.sqlserver_connection
    for offset in range(0, 20000, 500):
        connection.execute(insert(UsageEvent.__table__), [
            {"user_id": f"synthetic-{i % 200}", "dashboard": ("vl", "eid", "tb")[i % 3], "page": "/lab",
             "occurred_at": origin + timedelta(days=i // 10000, minutes=(i % 10000) // 200)}
            for i in range(offset, offset + 500)])
    statements = []
    selects = []
    def capture(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            selects.append(1)
        if "openldr_usage_events" in statement and "ORDER BY" in statement:
            statements.append((statement, parameters))
    event.listen(connection, "before_cursor_execute", capture)
    gc.collect()
    tracemalloc.start()
    try:
        started = perf_counter()
        response = app.test_client().get("/usage/summary/", headers=clerk_headers("sql-admin", admin=True),
                                        query_string={"interval_dates": "2026-11-01,2026-11-30"})
        elapsed = perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
        event.remove(connection, "before_cursor_execute", capture)
    assert response.status_code == 200, response.data
    assert response.get_json() == {"active_users": 200, "sessions": 1200, "sessions_per_user": 6.0,
                                   "previous": {"active_users": 0, "sessions": 0}}
    assert statements
    cursor = connection.connection.dbapi_connection.cursor()
    plans, fetched = [], 0
    try:
        cursor.execute("SET STATISTICS XML ON;")
        cursor.execute(*statements[0])
        while True:
            batch = cursor.fetchmany(1000)
            if not batch:
                break
            fetched += len(batch)
        while cursor.nextset():
            if cursor.description:
                for row in cursor:
                    if isinstance(row[0], str) and "ShowPlanXML" in row[0]:
                        plans.append(ET.fromstring(row[0]))
    finally:
        cursor.execute("SET STATISTICS XML OFF;")
        cursor.close()
    assert fetched == 20000 and plans, "SHOWPLAN permission and actual XML plan are required"
    ns = {"p": "http://schemas.microsoft.com/sqlserver/2004/07/showplan"}
    costs = [float(node.attrib["StatementSubTreeCost"]) for plan in plans
             for node in plan.findall(".//p:StmtSimple", ns) if "StatementSubTreeCost" in node.attrib]
    indexes = sorted({node.attrib["Index"] for plan in plans for node in plan.findall(".//p:Object", ns)
                      if "Index" in node.attrib})
    record_property("sqlserver_metrics", {"events": 20000, "users": 200, "selects": len(selects),
                                         "seconds": round(elapsed, 4), "peak_python_mib": round(peak / 1024**2, 3),
                                         "plan_estimated_costs": costs, "plan_indexes": indexes})
