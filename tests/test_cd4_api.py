"""Real published CD4 routes: authorization, validation, errors and Swagger."""
from unittest.mock import patch

import pytest

from configs import paths
from tests.test_token_verification import ISSUER, TB_ORIGIN, make_clerk_token, make_jwks
from utilities import token_verification as tv
from hiv.ad.cd4.services.cd4_summary import parse_params
from utilities.service_helpers import InvalidParameter

ENDPOINTS = [
    ("/hiv/ad/cd4/summary/indicators/", "hiv.ad.cd4.controllers.cd4_summary.indicators_service"),
    ("/hiv/ad/cd4/summary/indicators_by_month/", "hiv.ad.cd4.controllers.cd4_summary.indicators_by_month_service"),
]
RANGE = "2026-10-01,2026-10-31"


@pytest.fixture(autouse=True)
def configure(app, monkeypatch):
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", True)
    monkeypatch.setitem(app.config, "REPORT_CACHE_ENABLED", False)
    monkeypatch.setattr(paths, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(paths, "CLERK_AUTHORIZED_PARTIES", TB_ORIGIN)
    monkeypatch.setattr(tv, "_clerk_jwks", tv.JwksCache(make_jwks))
    monkeypatch.setattr("requests.sessions.Session.request", lambda *a, **k: pytest.fail("No external HTTP"))


def bearer(uid, dashboards=("ad",)):
    return {"Authorization": "Bearer " + make_clerk_token(sub=uid, openldr={"dashboards": list(dashboards)})}


@pytest.mark.parametrize("enforced", [False, True])
@pytest.mark.parametrize("role", ["ad", "global", "Admin", "vl", "dpi", "tb_gx", "tb_cl", "user"])
@pytest.mark.parametrize("url,target", ENDPOINTS)
def test_published_cd4_routes_obey_selected_policy(app, client, persisted_user, monkeypatch, enforced, role, url, target):
    uid = persisted_user(role=role)
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", enforced)
    allowed = enforced or role in {"ad", "global", "Admin"}
    with patch(target, return_value={"data": [], "totals": {}, "meta": {}}) as service:
        response = client.get(url, headers=bearer(uid), query_string={"interval_dates": RANGE})
    assert response.status_code == (200 if allowed else 403)
    assert service.call_count == int(allowed)


@pytest.mark.parametrize("url,target", ENDPOINTS)
def test_cd4_denies_missing_token_and_other_dashboard_before_query(client, persisted_user, url, target):
    uid = persisted_user(role="Admin")
    with patch(target) as service:
        assert client.get(url).status_code == 401
        assert client.get(url, headers=bearer(uid, ("vl",)), query_string={"interval_dates": "bad"}).status_code == 403
    service.assert_not_called()


@pytest.mark.parametrize("query", [
    {"interval_dates": "bad"}, {"interval_dates": "2026-02-30,2026-03-01"},
    {"interval_dates": "2026-10-31,2026-10-01"}, {"interval_dates": "2025-01-01,2026-10-31"},
    {"interval_dates": RANGE, "age_group": "unknown"},
    {"interval_dates": RANGE, "disaggregation": "invalid"},
    {"interval_dates": RANGE, "facility_type": ""},
    {"interval_dates": RANGE, "province": " "},
    {"interval_dates": RANGE, "health_facility": ["A", "B"]},
    {"interval_dates": RANGE, "age_group": ["lt15", "ge15"]},
    {"interval_dates": RANGE, "facility_type": "unknown"},
    {"interval_dates": RANGE, "date_basis": "AuthorisedDateTime"},
    {"interval_dates": RANGE, "art_status": "active"},
    {"interval_dates": ["2026-01-01", "2026-02-01", "2026-03-01"]},
])
def test_cd4_invalid_filters_are_400_without_clinical_query(client, persisted_user, query):
    uid = persisted_user(role="ad")
    # No dbo.CD4 exists in SQLite. Any query would fail, rather than return 400.
    assert client.get(ENDPOINTS[0][0], headers=bearer(uid), query_string=query).status_code == 400


def test_cd4_strict_date_and_filter_normalization():
    params = parse_params({"interval_dates": [" 2026-10-01 ", "2026-10-31"],
                           "province": [" Maputo ", "Maputo"], "disaggregation": "true",
                           "facility_type": "district", "age_group": "ge15"})
    assert params.provinces == ("Maputo",) and params.group_by == "health_facility"
    for dates in ("20261001,20261031", "1752-12-31,1753-01-01", "2026-01-01,", "2026-01-01,2026-01-01,extra"):
        with pytest.raises(InvalidParameter):
            parse_params({"interval_dates": dates})


@pytest.mark.parametrize("url,target", ENDPOINTS)
def test_cd4_errors_hide_sql_and_credentials(client, persisted_user, url, target, caplog):
    uid = persisted_user(role="ad")
    secret = "synthetic-sensitive-query-value"
    with patch(target, side_effect=RuntimeError(secret)):
        response = client.get(url, headers=bearer(uid), query_string={"interval_dates": RANGE})
    assert response.status_code == 500
    assert response.get_json() == {"status": "error", "code": 500, "message": "An error occurred"}
    assert secret not in response.get_data(as_text=True) + caplog.text


def test_cd4_patient_errors_hide_clinical_values(client, persisted_user, caplog):
    uid = persisted_user(role="ad")
    token = make_clerk_token(sub=uid, openldr={"dashboards": ["ad"], "patientData": True})
    secret = "synthetic-sensitive-patient-query"
    with patch("hiv.ad.cd4.controllers.cd4_summary.patients_by_facility_service", side_effect=RuntimeError(secret)):
        response = client.get("/hiv/ad/cd4/patients/by_facility/", headers={"Authorization": "Bearer " + token})
    assert response.status_code == 500
    assert secret not in response.get_data(as_text=True) + caplog.text


def test_cd4_swagger_reuses_common_parameters_and_documents_patient_contract():
    from tools.check_api_contract import create_contract_app
    app = create_contract_app()
    spec = app.test_client().get("/apispec_1.json").get_json()
    for url, _ in ENDPOINTS:
        operation = spec["paths"][url]["get"]
        assert set(operation["responses"]) >= {"200", "400", "401", "403", "500"}
        assert operation["responses"]["200"]["schema"]["$ref"] == "#/definitions/AdCd4Summary"
    assert spec["definitions"]["AdCd4Summary"]["type"] == "array"
    for url, _ in ENDPOINTS:
        refs = {p.get("$ref") for p in spec["paths"][url]["get"]["parameters"]}
        assert {"#/parameters/ProvinceParameter", "#/parameters/DistrictParameter",
                "#/parameters/HealthFacilityParameter", "#/parameters/IntervalDates"} <= refs
    assert "/hiv/ad/cd4/patients/by_facility/" in spec["paths"]
    assert app.test_client().get("/hiv/ad/patients/by_name/").status_code == 404


PATIENT_URL = "/hiv/ad/cd4/patients/by_facility/"


@pytest.mark.parametrize("enforced,role,patient_data,dashboards,expected", [
    (True, "ad", True, ["ad"], 200),
    (True, "Admin", False, ["ad"], 403),
    (True, "Admin", True, ["vl"], 403),
    (True, "vl", True, ["ad"], 200),
    (False, "ad", True, ["ad"], 403),
    (False, "global", True, ["ad"], 403),
    (False, "Admin", False, [], 200),
])
def test_cd4_actual_patient_route_permissions(app, client, persisted_user, monkeypatch,
                                            enforced, role, patient_data, dashboards, expected):
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", enforced)
    uid = persisted_user(role=role)
    token = make_clerk_token(sub=uid, openldr={"dashboards": dashboards, "patientData": patient_data})
    with patch("hiv.ad.cd4.controllers.cd4_summary.patients_by_facility_service",
               return_value={"status": "success", "data": []}) as service:
        response = client.get(PATIENT_URL, headers={"Authorization": "Bearer " + token})
    assert response.status_code == expected
    assert service.call_count == int(expected == 200)


def test_cd4_default_dates_province_and_drilldown():
    assert parse_params({}).group_by == "province"
    assert parse_params({"disaggregation": "yes"}).group_by == "district"
    assert parse_params({"facility_type": "district", "disaggregation": "1"}).group_by == "health_facility"
    assert parse_params({"facility_type": "health_facility"}).group_by == "health_facility"
    assert parse_params({"province": ["Niassa, Maputo", "Niassa"]}).provinces == ("Niassa", "Maputo")
    with patch("hiv.ad.cd4.services.cd4_summary.coerce_interval_dates",
               return_value=["2024-02-01", "2025-02-01"]):
        assert (parse_params({}).end - parse_params({}).start).days == 366


def test_cd4_complete_source_mapping_matches_supplied_ddl():
    from sqlalchemy import Boolean, CHAR, DateTime, Float, Integer, String
    from sqlalchemy.dialects.mssql import TINYINT
    from hiv.ad.cd4.models.cd4 import cd4_data
    expected = set("""id RequestID REFNO REGISTEREDDATE LOCATION WARD HOSPID NATIONALITY NATIONALID
    UNIQUEID SURNAME FIRSTNAME INITIALS REFDRCODE REFDR MEDAID MEDAIDNO BILLACCNO DOB DOBType TELHOME
    TELWORK MOBILE EMAIL HealthcareNo UUID OBRSetID LIMSPanelCode LIMSPanelDesc AuthorisedDateTime
    LIMSRejectionCode LIMSRejectionDesc CD3Count CD3Percentage CD4Count CD4Percentage
    THelperSuppressorRatio Remarks PoCCD4Count PoCCD4Percentage PoCCD4Percentage2 PoCRemarks
    CD4FinalResult AgeInYears AgeInDays HL7SexCode SpecimenDatetime RegisteredDateTime ReceivedDateTime
    AnalysisDateTime DateTimeStamp Versionstamp LIMSDateTimeStamp LIMSVersionstamp LOINCPanelCode
    HL7PriorityCode AdmitAttendDateTime CollectionVolume LIMSFacilityCode LIMSFacilityName LIMSProvinceName
    LIMSDistrictName RequestingFacilityCode RequestingFacilityName RequestingProvinceName
    RequestingDistrictName ReceivingFacilityCode ReceivingFacilityName ReceivingProvinceName
    ReceivingDistrictName TestingFacilityCode TestingFacilityName testingProvinceName TestingDistrictName
    LIMSPointOfCareDesc RequestTypeCode ICD10ClinicalInfoCodes ClinicalInfo HL7SpecimenSourceCode
    LIMSSpecimenSourceCode LIMSSpecimenSourceDesc HL7SpecimenSiteCode LIMSSpecimenSiteCode
    LIMSSpecimenSiteDesc WorkUnits CostUnits HL7SectionCode HL7ResultStatusCode RegisteredBy TestedBy
    AuthorisedBy OrderingNotes EncryptedPatientID HL7EthnicGroupCode Deceased Newborn HL7PatientClassCode
    AttendingDoctor ReferringRequestID Therapy LIMSAnalyzerCode TargetTimeDays TargetTimeMins Repeated
    CreatedAt EPTS EPTS_DATETIME""".split()) | {"ControlBeadAbsoluteCount "}
    assert {c.name for c in cd4_data.c} == expected
    assert not list(cd4_data.primary_key)
    assert cd4_data.c.id.identity is not None
    assert isinstance(cd4_data.c.Repeated.type, TINYINT)
    assert isinstance(cd4_data.c.Newborn.type, Boolean)
    assert isinstance(cd4_data.c.HL7SexCode.type, CHAR)
    assert cd4_data.c.RequestID.type.length == 26
    assert cd4_data.c.EPTS.type.length == 100
    assert cd4_data.c.ControlBeadAbsoluteCount.name.endswith(" ")
