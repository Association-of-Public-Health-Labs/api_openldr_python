"""Actual published CD4 Resources/services on the explicit SQL Server 2014 sandbox."""
from datetime import datetime

from flask_restful import Api
import pytest

from auth.user_model import User
from db.database import db
from hiv.ad.cd4.routes import cd4_routes
from tests.test_sqlserver_auth_usage import add_account, clerk_headers, sqlserver_api

URL = "/hiv/ad/cd4/summary/indicators/"
MONTHLY = "/hiv/ad/cd4/summary/indicators_by_month/"


@pytest.fixture
def cd4_api(sqlserver_api):
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = True
    connection = app.sqlserver_connection
    # Exact supplied types for the projected fields; no fabricated primary key.
    connection.exec_driver_sql("""CREATE TABLE dbo.CD4 (
        id int IDENTITY(1,1) NOT NULL, EncryptedPatientID varchar(80) NULL,
        RegisteredDateTime datetime NULL, CD4Count varchar(80) NULL, AgeInYears int NULL,
        RequestingProvinceName varchar(80) NULL, RequestingDistrictName varchar(80) NULL,
        RequestingFacilityCode varchar(80) NULL, LIMSRejectionCode varchar(80) NULL,
        LIMSRejectionDesc varchar(80) NULL
    );""")
    db.engines["ad"] = connection
    cd4_routes(Api(app))
    add_account("sql-cd4", "ad")
    app.cd4_headers = clerk_headers("sql-cd4", dashboards=["ad"])
    try:
        yield app
    finally:
        db.session.remove()
        db.engines.pop("ad", None)


def add(app, patient, value, stamp="2026-10-10", *, province="Maputo", age=30, rejected=False):
    app.sqlserver_connection.exec_driver_sql("""INSERT dbo.CD4
      (EncryptedPatientID, CD4Count, RegisteredDateTime, RequestingProvinceName,
       RequestingDistrictName, RequestingFacilityCode, AgeInYears, LIMSRejectionCode)
      VALUES (?, ?, ?, ?, 'District', 'US1', ?, ?);""",
      (patient, value, datetime.fromisoformat(stamp) if stamp else None, province, age, "R" if rejected else None))


def get(app, path=URL, dates="2026-10-01,2026-10-31", **filters):
    return app.test_client().get(path, headers=app.cd4_headers,
                                 query_string={"interval_dates": dates, **filters})


def test_cd4_native_counts_qc_versions_boundaries_and_no_patient_output(cd4_api):
    app = cd4_api
    add(app, "synthetic-a", "120", "2026-10-01", province="Niassa")
    for patient, value, options in (
        ("synthetic-a", "150", {}), ("synthetic-b", "200", {"province": "Niassa"}),
        ("synthetic-c", "<200", {}), ("synthetic-d", " ", {}),
        ("synthetic-young", "50", {"age": 14}), (None, "25", {}),
        ("synthetic-next", "10", {"stamp": "2026-11-01"}),
        ("synthetic-rejected", "100", {"rejected": True}), ("synthetic-negative", "-1", {}),
        ("synthetic-no-age", "100", {"age": None}),
        ("CaseSensitive", "100", {}), ("casesensitive", "100", {}),
        ("synthetic-no-date", "100", {"stamp": None}),
    ):
        add(app, patient, value, **options)
    response = get(app)
    assert response.status_code == 200, response.data
    body = response.get_json()
    total = body["totals"]
    assert [total[name] for name in ("registered_patients", "result_available_patients", "low_cd4_patients")] == [10, 6, 5]
    assert total["result_available_percent"] == 60 and total["low_cd4_percent"] == 83.33
    for metric in ("missing_result_patients", "unparsed_result_patients", "negative_result_patients",
                   "rejected_result_patients", "unknown_age_patients"):
        assert total[metric] == 1
    assert body["meta"]["quality"] == {"source_rows": 12, "excluded_missing_patient_key_rows": 1, "discarded_version_rows": 1}
    assert "synthetic-a" not in response.get_data(as_text=True)
    assert body["data"] == [total]
    assert app.sqlserver_connection.exec_driver_sql("SELECT COUNT_BIG(*) FROM dbo.CD4").scalar_one() == 14


def test_cd4_native_months_and_period_distincts(cd4_api):
    add(cd4_api, "synthetic-a", "100", "2026-08-01")
    add(cd4_api, "synthetic-a", "200", "2026-10-31T23:59:59")
    response = get(cd4_api, MONTHLY, "2026-08-01,2026-10-31")
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert [r["registered_patients"] for r in body["data"]] == [1, 0, 1]
    assert [r["low_cd4_patients"] for r in body["data"]] == [1, 0, 0]
    assert body["totals"]["registered_patients"] == 1
    assert body["totals"]["low_cd4_patients"] == 0
    assert body["data"][1]["low_cd4_percent"] is None


@pytest.mark.parametrize("age_group,expected", [(None, 4), ("lt15", 1), ("ge15", 1)])
def test_cd4_native_age_filters(cd4_api, age_group, expected):
    for patient, age in (("young", 14), ("adult", 15), ("unknown", None), ("bad", -1)):
        add(cd4_api, patient, "100", age=age)
    response = get(cd4_api, **({"age_group": age_group} if age_group else {}))
    assert response.status_code == 200
    assert response.get_json()["totals"]["registered_patients"] == expected


@pytest.mark.parametrize("level", ["province", "district", "health_facility"])
def test_cd4_native_geography_grouping_and_filter_before_version(cd4_api, level):
    add(cd4_api, "moving-person", "100", "2026-10-01", province="Niassa")
    add(cd4_api, "moving-person", "200", "2026-10-02", province="Maputo")
    add(cd4_api, "other", "150", province="Niassa")
    response = get(cd4_api, disaggregation="true", facility_type=level)
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert len(body["data"]) == 2 and body["totals"]["registered_patients"] == 2
    assert sum(r["registered_patients"] for r in body["data"]) == 2
    filtered = get(cd4_api, province="Niassa", district="District", health_facility="US1").get_json()
    assert filtered["totals"]["registered_patients"] == filtered["totals"]["low_cd4_patients"] == 2


def test_cd4_native_empty_months_zero_denominators_and_maximum_date(cd4_api):
    body = get(cd4_api).get_json()
    assert body["totals"]["registered_patients"] == 0 and body["totals"]["low_cd4_percent"] is None
    body = get(cd4_api, MONTHLY, "9999-12-01,9999-12-30").get_json()
    assert [(r["year"], r["month"]) for r in body["data"]] == [(9999, 12)]
    add(cd4_api, "synthetic-a", "unknown")
    body = get(cd4_api).get_json()
    assert body["totals"]["result_available_patients"] == 0 and body["totals"]["low_cd4_percent"] is None


def test_cd4_native_latest_rejection_supersedes_numeric_result(cd4_api):
    add(cd4_api, "synthetic-a", "100", "2026-10-01")
    add(cd4_api, "synthetic-a", "100", "2026-10-02", rejected=True)
    body = get(cd4_api).get_json()
    assert body["totals"]["registered_patients"] == 1
    assert body["totals"]["result_available_patients"] == 0
    assert body["totals"]["rejected_result_patients"] == 1


def test_cd4_native_duplicate_ids_fail_generically_and_jwt_revocation(cd4_api):
    add(cd4_api, "synthetic-a", "100")
    cd4_api.sqlserver_connection.exec_driver_sql("""SET IDENTITY_INSERT dbo.CD4 ON;
      INSERT dbo.CD4(id, EncryptedPatientID, CD4Count, RegisteredDateTime)
      VALUES (1, 'synthetic-b', '200', '20261010'); SET IDENTITY_INSERT dbo.CD4 OFF;""")
    response = get(cd4_api)
    assert response.status_code == 500
    assert response.get_json() == {"status": "error", "code": 500, "message": "An error occurred"}
    db.session.get(User, "sql-cd4").is_active = False
    db.session.commit()
    assert get(cd4_api).status_code == get(cd4_api, MONTHLY).status_code == 401
