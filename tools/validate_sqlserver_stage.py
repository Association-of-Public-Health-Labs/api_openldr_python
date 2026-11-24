"""Run Stage 4 only against an explicit empty SQL Server 2014 test database.

python -m tools.validate_sqlserver_stage

Requires the two OPENLDR_DEACTIVATION_SQLSERVER_TEST_* variables. No fallback
to application settings. Returns 2 for missing/invalid target, 1 for failed or
skipped integration, and 0 only when every selected real SQL case passed.
"""
import argparse
import json
import os
from pathlib import Path
import sys

from tools.sqlserver_test_target import configured_target, inspect_target

ROOT = Path(__file__).resolve().parents[1]


class IntegrationGate:
    def __init__(self):
        self.required = set()
        self.passed = set()
        self.deselected = False
        self.metrics = []

    def pytest_collection_modifyitems(self, items):
        self.required = {item.nodeid for item in items
                         if {"sqlserver_sandbox", "sqlserver_api"}.intersection(item.fixturenames)}

    def pytest_runtest_logreport(self, report):
        if report.nodeid in self.required and report.when == "call" and report.passed:
            self.passed.add(report.nodeid)
            self.metrics.extend(value for name, value in getattr(report, "user_properties", ())
                                if name == "sqlserver_metrics")

    def pytest_deselected(self, items):
        if any({"sqlserver_sandbox", "sqlserver_api"}.intersection(item.fixturenames) for item in items):
            self.deselected = True

    def pytest_sessionfinish(self, session, exitstatus):
        if not self.required or self.required != self.passed or self.deselected:
            session.exitstatus = 1


def main(argv=None):
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args(argv)
    try:
        target = configured_target()
        if target is None:
            raise ValueError("Configure both OPENLDR_DEACTIVATION_SQLSERVER_TEST_* variables")
    except ValueError as exc:
        print(f"PENDING: {exc}", file=sys.stderr)
        return 2

    import pyodbc
    try:
        connection = pyodbc.connect(target.connection_string, autocommit=True, timeout=5)
        try:
            connection.timeout = 10
            facts = inspect_target(connection, target, require_2014=True)
        finally:
            connection.close()
    except ValueError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    except pyodbc.Error:
        print("PENDING: could not connect to or inspect the explicit SQL test target", file=sys.stderr)
        return 2

    print(json.dumps({"target_verified": facts}))
    import pytest
    gate = IntegrationGate()
    # Fixed certification suite: inherited -k/-m/--showlocals must not hide SQL
    # cases or expose an ODBC URL in error locals. Restore the caller's options.
    inherited_options = os.environ.pop("PYTEST_ADDOPTS", None)
    try:
        result = pytest.main([
            str(ROOT / "tests/test_user_deactivation_migration.py"),
            str(ROOT / "tests/test_sqlserver_auth_usage.py"), "-q", "-rs", "--tb=short",
            "-o", "addopts=",
        ], plugins=[gate])
    finally:
        if inherited_options is not None:
            os.environ["PYTEST_ADDOPTS"] = inherited_options
    complete = bool(gate.required) and gate.required == gate.passed
    print(json.dumps({"real_sql_cases": len(gate.required), "real_sql_passed": len(gate.passed),
                      "complete": complete and result == 0, "metrics": gate.metrics}))
    return 0 if result == 0 and complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
