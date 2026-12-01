"""Explicit disposable SQL target. Never discovers application credentials."""
from dataclasses import dataclass, field
import os
import re

DATABASE_ENV = "OPENLDR_DEACTIVATION_SQLSERVER_TEST_DATABASE"
CONNECTION_ENV = "OPENLDR_DEACTIVATION_SQLSERVER_TEST_CONNECTION_STRING"
DATABASE_PATTERN = re.compile(r"OpenLDR_API_test_deactivation_[A-Za-z0-9_]{1,64}\Z")


@dataclass(frozen=True)
class TestTarget:
    database: str
    connection_string: str = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.database, str) or not DATABASE_PATTERN.fullmatch(self.database):
            raise ValueError("A disposable OpenLDR_API_test_deactivation_ database is required")
        if not isinstance(self.connection_string, str) or not self.connection_string.strip():
            raise ValueError("An explicit SQL Server test connection is required")


def configured_target(environ=None):
    environ = os.environ if environ is None else environ
    database, connection = environ.get(DATABASE_ENV), environ.get(CONNECTION_ENV)
    if not database and not connection:
        return None
    if not database or not connection:
        raise ValueError("Both explicit SQL Server test variables are required")
    if not isinstance(database, str) or not DATABASE_PATTERN.fullmatch(database):
        raise ValueError("A disposable OpenLDR_API_test_deactivation_ database is required")
    return TestTarget(database, connection)


def inspect_target(connection, target, *, require_2014=False):
    """Read-only refusal before any DDL; accepts a DBAPI connection."""
    cursor = connection.cursor()
    try:
        database = cursor.execute("SELECT DB_NAME();").fetchone()[0]
        if database != target.database:
            raise ValueError("SQL connection selected a different database; writes refused")
        version = str(cursor.execute("SELECT SERVERPROPERTY('ProductVersion');").fetchone()[0])
        major = int(version.split(".")[0])
        compatibility = cursor.execute(
            "SELECT compatibility_level FROM sys.databases WHERE name = DB_NAME();"
        ).fetchone()[0]
        if major < 12 or compatibility < 120:
            raise ValueError("SQL Server 2014 or newer and compatibility 120 or newer are required")
        if require_2014 and (major != 12 or compatibility != 120):
            raise ValueError("Stage 4 certification requires SQL Server 2014, major 12, compatibility 120")
        tables = cursor.execute("SELECT COUNT(*) FROM sys.tables WHERE is_ms_shipped = 0;").fetchone()[0]
        if tables:
            raise ValueError("The disposable SQL test database must contain no user tables")
        return {"database": database, "major_version": major, "compatibility_level": compatibility}
    finally:
        cursor.close()
