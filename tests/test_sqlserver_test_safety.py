"""Refusal logic and SQL assets only; these tests never claim engine validation."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.sqlserver_test_target import TestTarget as Target, configured_target, inspect_target, DATABASE_ENV, CONNECTION_ENV
from tools import validate_sqlserver_stage as runner
from tests.test_user_deactivation_migration import _without_comments, _sandbox_script
from tests.test_sqlserver_auth_usage import USAGE_MIGRATION

NAME = "OpenLDR_API_test_deactivation_synthetic"
SECRET = "PWD=synthetic-never-print"


@pytest.mark.parametrize("values", [{DATABASE_ENV: NAME}, {CONNECTION_ENV: SECRET},
                                   {DATABASE_ENV: "Utils", CONNECTION_ENV: SECRET},
                                   {DATABASE_ENV: NAME + "]; DROP DATABASE x", CONNECTION_ENV: SECRET}])
def test_target_must_be_explicit_complete_and_disposable(values):
    with pytest.raises(ValueError):
        configured_target(values)


def test_no_application_fallback_and_no_secret_in_target_repr():
    assert configured_target({"DB_USERS": "Utils", "DB_PASSWORD": SECRET}) is None
    target = configured_target({DATABASE_ENV: NAME, CONNECTION_ENV: SECRET})
    assert SECRET not in repr(target) and SECRET not in str(target)


@pytest.mark.parametrize("name", ["Utils", "master", "production", "", None])
def test_manually_constructed_targets_cannot_bypass_name_guard(name):
    with pytest.raises(ValueError):
        Target(name, SECRET)


class FakeConnection:
    def __init__(self, database=NAME, version="12.0.6433", compatibility=120, tables=0):
        self.cursor_object = Mock()
        self.cursor_object.execute.return_value = self.cursor_object
        self.cursor_object.fetchone.side_effect = [(database,), (version,), (compatibility,), (tables,)]

    def cursor(self):
        return self.cursor_object


@pytest.mark.parametrize("fields", [{"database": "Utils"}, {"tables": 1}, {"version": "11.0"},
                                   {"compatibility": 110}, {"version": "16.0"}, {"compatibility": 130}])
def test_refusals_issue_read_only_metadata_queries_and_close_cursor(fields):
    connection = FakeConnection(**fields)
    with pytest.raises(ValueError):
        inspect_target(connection, Target(NAME, SECRET), require_2014=True)
    assert all(call.args[0].startswith("SELECT") for call in connection.cursor_object.execute.call_args_list)
    connection.cursor_object.close.assert_called_once()


def test_inspection_reports_version_and_rejects_any_existing_user_table():
    connection = FakeConnection()
    assert inspect_target(connection, Target(NAME, SECRET), require_2014=True) == {
        "database": NAME, "major_version": 12, "compatibility_level": 120}
    assert "is_ms_shipped = 0" in connection.cursor_object.execute.call_args_list[-1].args[0]


def test_stage_runner_missing_configuration_is_failure_not_success_or_sqlite(monkeypatch, capsys):
    monkeypatch.delenv(DATABASE_ENV, raising=False)
    monkeypatch.delenv(CONNECTION_ENV, raising=False)
    monkeypatch.setattr("pyodbc.connect", lambda *a, **k: pytest.fail("Must not connect"))
    assert runner.main([]) == 2
    assert "PENDING" in capsys.readouterr().err


def test_stage_runner_refuses_before_pytest_on_wrong_database(monkeypatch, capsys):
    monkeypatch.setenv(DATABASE_ENV, NAME)
    monkeypatch.setenv(CONNECTION_ENV, SECRET)
    connection = FakeConnection(database="Utils")
    connection.close = Mock()
    monkeypatch.setattr("pyodbc.connect", lambda *a, **k: connection)
    assert runner.main([]) == 2
    connection.close.assert_called_once()
    assert SECRET not in capsys.readouterr().err


def test_stage_runner_hides_driver_exception_details(monkeypatch, capsys):
    import pyodbc
    monkeypatch.setenv(DATABASE_ENV, NAME)
    monkeypatch.setenv(CONNECTION_ENV, SECRET)
    def fail(*args, **kwargs):
        raise pyodbc.Error("28000", SECRET)
    monkeypatch.setattr(pyodbc, "connect", fail)
    assert runner.main([]) == 2
    output = capsys.readouterr()
    assert SECRET not in output.out + output.err


def test_stage_runner_fixes_suite_options_and_restores_environment(monkeypatch, capsys):
    import os
    monkeypatch.setenv(DATABASE_ENV, NAME)
    monkeypatch.setenv(CONNECTION_ENV, SECRET)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k omit --showlocals")
    connection = FakeConnection()
    connection.close = Mock()
    monkeypatch.setattr("pyodbc.connect", lambda *a, **k: connection)
    def execute(args, plugins):
        assert "PYTEST_ADDOPTS" not in os.environ
        assert "addopts=" in args
        plugins[0].required = plugins[0].passed = {"synthetic-control-only"}
        return 0
    monkeypatch.setattr(pytest, "main", execute)
    assert runner.main([]) == 0
    assert os.environ["PYTEST_ADDOPTS"] == "-k omit --showlocals"
    assert SECRET not in capsys.readouterr().out


@pytest.mark.parametrize("passed", [set(), {"sql-1"}])
def test_gate_cannot_accept_skipped_or_unexecuted_integration_cases(passed):
    gate = runner.IntegrationGate()
    gate.required, gate.passed = {"sql-1", "sql-2"}, passed
    session = SimpleNamespace(exitstatus=0)
    gate.pytest_sessionfinish(session, 0)
    assert session.exitstatus == 1


def test_gate_requires_real_fixture_cases_and_all_call_reports():
    gate = runner.IntegrationGate()
    gate.pytest_collection_modifyitems([
        SimpleNamespace(nodeid="static", fixturenames=[]),
        SimpleNamespace(nodeid="sql-1", fixturenames=["sqlserver_sandbox"]),
        SimpleNamespace(nodeid="sql-2", fixturenames=["sqlserver_api"]),
    ])
    for name in ("static", "sql-1", "sql-2"):
        gate.pytest_runtest_logreport(SimpleNamespace(nodeid=name, when="call", passed=True))
    assert gate.required == gate.passed == {"sql-1", "sql-2"}
    session = SimpleNamespace(exitstatus=0)
    gate.pytest_sessionfinish(session, 0)
    assert session.exitstatus == 0


def test_gate_with_no_real_sql_cases_refuses_success():
    gate = runner.IntegrationGate()
    session = SimpleNamespace(exitstatus=0)
    gate.pytest_sessionfinish(session, 0)
    assert session.exitstatus == 1


def test_gate_refuses_deselected_integration_even_when_selected_cases_pass():
    gate = runner.IntegrationGate()
    gate.required = gate.passed = {"sql-1"}
    gate.pytest_deselected([SimpleNamespace(fixturenames=["sqlserver_api"])])
    session = SimpleNamespace(exitstatus=0)
    gate.pytest_sessionfinish(session, 0)
    assert session.exitstatus == 1


def test_usage_migration_is_guarded_transactional_and_preserves_existing_rows():
    import re
    sql = _without_comments(USAGE_MIGRATION.read_text(encoding="utf-8"))
    assert sql.count("USE [Utils];") == sql.count("DB_NAME() <> N'Utils'") == 1
    assert sql.index("DB_NAME() <> N'Utils'") < sql.index("CREATE TABLE")
    assert "SET XACT_ABORT ON" in sql and "BEGIN TRANSACTION" in sql and "COMMIT TRANSACTION" in sql
    assert "BEGIN CATCH" in sql and "ROLLBACK TRANSACTION" in sql
    assert re.search(r"\b(?:UPDATE|DELETE|MERGE|TRUNCATE)\b", sql, re.IGNORECASE) is None
    assert "sys.columns" in sql and "sys.default_constraints" in sql and "sys.index_columns" in sql
    for unsupported in ("CREATE OR ALTER", "DROP TABLE IF EXISTS", "OPENJSON", "STRING_AGG", "GETDATE()"):
        assert unsupported not in sql.upper()
    sandbox = _sandbox_script(USAGE_MIGRATION, NAME)
    assert "USE [Utils];" not in sandbox and f"USE [{NAME}];" in sandbox
