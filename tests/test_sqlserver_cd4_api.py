"""Published CD4 routes on the explicit disposable SQL Server 2014 target."""
from datetime import datetime

from flask_restful import Api
from flask_jwt_extended import create_access_token
import pytest
from sqlalchemy.schema import CreateTable

from auth.user_model import User
from db.database import db
from hiv.ad.cd4.models.cd4 import cd4_data
from hiv.ad.cd4.routes import cd4_routes
from tests.test_sqlserver_auth_usage import add_account, clerk_headers, sqlserver_api
from usage.models import PatientAccessLog

URL = "/hiv/ad/cd4/summary/indicators/"
MONTHLY = "/hiv/ad/cd4/summary/indicators_by_month/"
PATIENT = "/hiv/ad/cd4/patients/by_facility/"


@pytest.fixture
def cd4_api(sqlserver_api):
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = True
    connection = app.sqlserver_connection
    connection.execute(CreateTable(cd4_data))
    db.engines["ad"] = connection
    cd4_routes(Api(app))
    add_account("sql-cd4", "ad")
    app.cd4_headers = clerk_headers("sql-cd4", dashboards=["ad"])
    try:
        yield app
    finally:
        db.session.remove()
        db.engines.pop("ad", None)


def add(app, patient, value, stamp="2026-10-10", *, province="Maputo", district="District",
        facility="Health Centre", age=30, rejected=False, analysis="same", authorised="same", count="999"):
    def dt(value):
        return datetime.fromisoformat(value) if value else None
    app.sqlserver_connection.exec_driver_sql("""INSERT dbo.CD4
      (EncryptedPatientID, CD4FinalResult, CD4Count, RegisteredDateTime, AnalysisDateTime,
       AuthorisedDateTime, RequestingProvinceName, RequestingDistrictName,
       RequestingFacilityCode, RequestingFacilityName, AgeInYears, LIMSRejectionCode, FIRSTNAME, SURNAME)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'US1', ?, ?, ?, 'Synthetic', 'Patient');""",
      (patient, value, count, dt(stamp), dt(stamp if analysis == "same" else analysis),
       dt(stamp if authorised == "same" else authorised), province, district, facility, age, "R" if rejected else None))


def get(app, path=URL, dates="2026-10-01,2026-10-31", headers=None, **filters):
    return app.test_client().get(path, headers=headers or app.cd4_headers,
                                 query_string={"interval_dates": dates, **filters})


def total(body, key):
    assert isinstance(body, list)
    return sum(row[key] for row in body)


def test_cd4_native_counts_qc_versions_boundaries_and_final_result(cd4_api):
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
    assert [total(body, name) for name in ("registered_patients", "tested_patients", "result_available_patients", "low_cd4_patients")] == [10, 10, 6, 5]
    for metric in ("missing_result_patients", "unparsed_result_patients", "negative_result_patients",
                   "rejected_result_patients", "unknown_age_patients"):
        assert total(body, metric) == 1
    assert {r["requesting_facility"] for r in body} == {"Niassa", "Maputo"}
    assert "synthetic-a" not in response.get_data(as_text=True)
    assert app.sqlserver_connection.exec_driver_sql("SELECT COUNT_BIG(*) FROM dbo.CD4").scalar_one() == 14


def test_cd4_native_months_and_period_distincts(cd4_api):
    add(cd4_api, "synthetic-a", "100", "2026-08-01")
    add(cd4_api, "synthetic-a", "200", "2026-10-31T23:59:59")
    response = get(cd4_api, MONTHLY, "2026-08-01,2026-10-31")
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert [r["registered_patients"] for r in body] == [1, 0, 1]
    assert [r["low_cd4_patients"] for r in body] == [1, 0, 0]
    period = get(cd4_api, dates="2026-08-01,2026-10-31").get_json()
    assert total(period, "registered_patients") == 1 and total(period, "low_cd4_patients") == 0
    assert body[1]["low_cd4_percent"] is None


@pytest.mark.parametrize("age_group,expected", [(None, 4), ("lt15", 1), ("ge15", 1)])
def test_cd4_native_age_filters(cd4_api, age_group, expected):
    for patient, age in (("young", 14), ("adult", 15), ("unknown", None), ("bad", -1)):
        add(cd4_api, patient, "100", age=age)
    response = get(cd4_api, **({"age_group": age_group} if age_group else {}))
    assert response.status_code == 200
    assert total(response.get_json(), "registered_patients") == expected


@pytest.mark.parametrize("level", ["province", "district", "health_facility"])
def test_cd4_native_geography_grouping_and_filter_before_version(cd4_api, level):
    add(cd4_api, "moving-person", "100", "2026-10-01", province="Niassa", district="North")
    add(cd4_api, "moving-person", "200", "2026-10-02", province="Maputo", district="South")
    add(cd4_api, "other", "150", province="Niassa", district="North")
    response = get(cd4_api, facility_type=level)
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert len(body) == 2 and total(body, "registered_patients") == 2
    filtered = get(cd4_api, province="Niassa", district="North", health_facility="Health Centre").get_json()
    assert total(filtered, "registered_patients") == total(filtered, "low_cd4_patients") == 2
    assert get(cd4_api, health_facility="US1").get_json() == []  # names, not codes
    drill = get(cd4_api, province="Niassa", disaggregation="true").get_json()
    assert drill[0]["requesting_facility"] == "North"
    drill = get(cd4_api, district="North", facility_type="district", disaggregation="yes").get_json()
    assert drill[0]["requesting_facility"] == "Health Centre"


def test_cd4_native_empty_and_maximum_date(cd4_api):
    assert get(cd4_api).get_json() == []
    assert get(cd4_api, MONTHLY, "9999-12-01,9999-12-30").get_json() == []
    add(cd4_api, "synthetic-a", "unknown")
    body = get(cd4_api).get_json()
    assert total(body, "result_available_patients") == 0 and body[0]["low_cd4_percent"] is None


def test_cd4_native_latest_rejection_supersedes_numeric_result(cd4_api):
    add(cd4_api, "synthetic-a", "100", "2026-10-01")
    add(cd4_api, "synthetic-a", "100", "2026-10-02", rejected=True)
    body = get(cd4_api).get_json()
    assert total(body, "registered_patients") == 1
    assert total(body, "result_available_patients") == 0
    assert total(body, "rejected_result_patients") == 1


def test_cd4_native_duplicate_ids_fail_generically_and_jwt_revocation(cd4_api):
    add(cd4_api, "synthetic-a", "100")
    cd4_api.sqlserver_connection.exec_driver_sql("""SET IDENTITY_INSERT dbo.CD4 ON;
      INSERT dbo.CD4(id, EncryptedPatientID, CD4FinalResult, RegisteredDateTime)
      VALUES (1, 'synthetic-b', '200', '20261010'); SET IDENTITY_INSERT dbo.CD4 OFF;""")
    response = get(cd4_api)
    assert response.status_code == 500
    assert response.get_json() == {"status": "error", "code": 500, "message": "An error occurred"}
    db.session.get(User, "sql-cd4").is_active = False
    db.session.commit()
    assert get(cd4_api).status_code == get(cd4_api, MONTHLY).status_code == get(cd4_api, PATIENT).status_code == 401


def test_cd4_native_independent_registration_analysis_authorisation_dates(cd4_api):
    add(cd4_api, "different-months", "100", "2026-08-31T23:59:59", analysis="2026-09-01", authorised="2026-10-31T23:59:59")
    # NULL final result cannot fall back to numeric CD4Count.
    add(cd4_api, "missing-final", None, "2026-08-01", analysis="2026-09-01", authorised=None, count="100")
    add(cd4_api, "no-analysis", "50", "2026-10-01", analysis=None, authorised="2026-10-01")
    august = get(cd4_api, dates="2026-08-01,2026-08-31").get_json()[0]
    assert (august["registered_patients"], august["tested_patients"]) == (2, 0)
    september = get(cd4_api, dates="2026-09-01,2026-09-30").get_json()[0]
    assert (september["registered_patients"], september["tested_patients"], september["low_cd4_patients"]) == (0, 2, 1)
    assert september["result_available_percent"] == 50 and september["low_cd4_percent"] == 100
    october = get(cd4_api).get_json()[0]
    assert (october["registered_patients"], october["tested_patients"]) == (1, 0)
    authorised = get(cd4_api, test_date_basis="authorised").get_json()[0]
    assert (authorised["registered_patients"], authorised["low_cd4_patients"]) == (1, 2)
    monthly = get(cd4_api, MONTHLY, "2026-08-01,2026-10-31").get_json()
    assert [r["registered_patients"] for r in monthly] == [2, 0, 1]
    assert [r["tested_patients"] for r in monthly] == [0, 2, 0]


@pytest.mark.parametrize("enforced", [False, True])
def test_cd4_native_patient_drilldown_paging_permissions_audit_and_revocation(cd4_api, enforced, caplog):
    app = cd4_api
    app.config.update(PERMISSIONS_ENFORCED=enforced, REPORT_CACHE_ENABLED=True)
    add_account("sql-cd4-admin", "Admin")
    authorized = clerk_headers("sql-cd4-admin", dashboards=["ad"], patientData=True)
    for i, value in enumerate(("100", "200", None)):
        add(app, "synthetic-" + str(i), value, "2026-09-01", analysis="2026-10-02", authorised="2026-10-03")
    add(app, "synthetic-0", "150", "2026-09-02", analysis="2026-10-04", authorised="2026-10-05")
    assert get(app, PATIENT).status_code == 403
    # Human AD grant plus patientData works independently of a stored Admin role.
    if enforced:
        human = clerk_headers("sql-cd4", dashboards=["ad"], patientData=True)
        assert get(app, PATIENT, headers=human, date_basis="analysis").get_json()["total_count"] == 3
    add_account("svc-sqlserver-service", "Admin", username="sqlserver-service")
    service_token = create_access_token(identity="svc-sqlserver-service", additional_claims={"user_name": "sqlserver-service"})
    assert get(app, PATIENT, headers={"Authorization": "Bearer " + service_token}).status_code == 403
    response = get(app, PATIENT, headers=authorized, date_basis="analysis", province="Maputo",
                   district="District", health_facility="Health Centre", per_page="1")
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert (body["status"], body["total_count"], body["total_pages"], body["per_page"]) == ("success", 3, 3, 1)
    assert body["data"][0]["result"] == "150" and body["data"][0]["cd4_count"] == "999"
    assert body["data"][0]["name"] == "Synthetic Patient"
    assert body["data"][0]["analysis_date"].startswith("2026-10-04")
    assert get(app, PATIENT, headers=authorized).get_json()["total_count"] == 0
    low = get(app, PATIENT, headers=authorized, date_basis="analysis", result_type="low").get_json()
    assert low["total_count"] == 1 and low["data"][0]["result"] == "150"
    capped = get(app, PATIENT, headers=authorized, date_basis="authorised", per_page="1000").get_json()
    assert capped["per_page"] == 500 and capped["total_count"] == 3
    for invalid in ({"page": "0"}, {"per_page": "-1"}, {"page": "x"},
                    {"date_basis": "CreatedAt"}, {"result_type": "positive"}):
        assert get(app, PATIENT, headers=authorized, **invalid).status_code == 400
    logs = PatientAccessLog.query.filter_by(user_id="sql-cd4-admin").all()
    assert any((entry.dashboard, entry.endpoint, entry.row_count) == ("ad", PATIENT, 1) for entry in logs)
    assert "Synthetic Patient" not in caplog.text
    db.session.get(User, "sql-cd4-admin").is_active = False
    db.session.commit()
    assert get(app, PATIENT, headers=authorized, date_basis="analysis").status_code == 401
    assert get(app).status_code == 200  # other active account still works


def test_cd4_native_patient_filter_applied_after_latest_version(cd4_api):
    add(cd4_api, "changed-result", "100", "2026-10-01")
    add(cd4_api, "changed-result", "250", "2026-10-02")
    headers = clerk_headers("sql-cd4", dashboards=["ad"], patientData=True)
    body = get(cd4_api, PATIENT, headers=headers, date_basis="analysis", result_type="low").get_json()
    assert body["total_count"] == 0
    body = get(cd4_api, PATIENT, headers=headers, date_basis="analysis", result_type="available").get_json()
    assert body["total_count"] == 1 and body["data"][0]["result"] == "250"
