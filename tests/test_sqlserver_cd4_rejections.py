"""Rejection families through real HTTP and SQL Server 2014, disposable target only."""
import pytest
from auth.user_model import User
from db.database import db
from tests.test_sqlserver_cd4_api import cd4_api, sqlserver_api, get
from tests.test_sqlserver_cd4_reporting import sample
from tests.test_sqlserver_auth_usage import clerk_headers

URL = "/hiv/ad/cd4/{area}/rejection_reasons/"


def reject(app, code, description=None, **kwargs):
    sample(app, "private-synthetic-patient", "199", **kwargs)
    app.sqlserver_connection.exec_driver_sql("""UPDATE dbo.CD4 SET
        LIMSRejectionCode=?, LIMSRejectionDesc=? WHERE id=(SELECT MAX(id) FROM dbo.CD4)""", (code, description))


@pytest.mark.parametrize("area", ["laboratories", "facilities"])
def test_supplied_aliases_merge_and_source_counts_reconcile(cd4_api, area):
    aliases = {
        "expired_specimen": ["48HRS", "OLD48", "DAY3", "OLD30", "AM30D", "15DIA"],
        "missing_specimen": ["NSRP", "RSA", "EMPT"], "clotted_specimen": ["COA", "CLOT"],
        "technical_failure": ["MACH ", "ERRTC"], "laboratory_accident": ["ACC"],
        "repeat_collection": ["REPIT", "SPUN2", "REJOL"], "reagent_shortage": ["FDR", "OS"],
        "duplicate_registration": ["DUPRG"], "insufficient_specimen": ["INS"],
        "haemolysed_specimen": ["HAEM"], "inadequate_label": ["INLS"],
        "unlabelled_specimen": ["AMONR", "SPUN"], "wrong_container": ["ERR", "INCT"],
        "name_mismatch": ["NAME"], "contaminated_specimen": ["CONU", "AMCON"],
        "dry_specimen": ["DRY"], "missing_clinical_details": ["NOCD"],
        "other": ["OUTR", "COM", "PRTLA", "NEW-CODE"],
    }
    for codes in aliases.values():
        for code in codes:
            reject(cd4_api, code)
    # Same source pair repeated is counted, not deduplicated as a patient.
    reject(cd4_api, "OLD48")
    reject(cd4_api, None, None)
    response = get(cd4_api, URL.format(area=area))
    assert response.status_code == 200, response.data
    body = response.get_json()
    actual = {row["rejection_group"]: row["total"] for row in body}
    expected = {group: len(codes) + (group == "expired_specimen") for group, codes in aliases.items()}
    assert actual == expected
    for row in body:
        assert row["total"] == sum(pair["total"] for pair in row["source_reasons"])
    expired = next(row for row in body if row["rejection_group"] == "expired_specimen")
    assert expired["rejection_code"] == "48HRS"
    assert next(p["total"] for p in expired["source_reasons"] if p["rejection_code"] == "OLD48") == 2
    rejected = get(cd4_api, "/hiv/ad/cd4/" + area + "/rejected_samples/").get_json()
    assert sum(actual.values()) == sum(row["total"] for row in rejected)
    assert "private-synthetic" not in response.get_data(as_text=True)


@pytest.mark.parametrize("area", ["laboratories", "facilities"])
def test_normalization_missing_code_description_fallback_and_conflict_policy(cd4_api, area):
    for code, description in [
        (" coa ", None), ("CLOT", "Clotted anti coagulated sample"),
        (None, "  amostra coagulada  "), ("", "REQUISI\u00c7\u00c3O SEM AMOSTRA"),
        ("   ", "specimen UNLABELLED"), ("MACH", "No Specimen Received"),
        ("unmapped", "Amostra Coagulada"), (None, "Unrecognized reason"),
    ]:
        reject(cd4_api, code, description)
    response = get(cd4_api, URL.format(area=area))
    assert response.status_code == 200, response.data
    body = {row["rejection_group"]: row for row in response.get_json()}
    assert {key: row["total"] for key, row in body.items()} == {
        "clotted_specimen": 3, "missing_specimen": 1, "unlabelled_specimen": 1,
        "technical_failure": 1, "other": 2}
    assert body["technical_failure"]["source_reasons"][0]["rejection_reason"] == "No Specimen Received"
    assert {pair["rejection_code"] for pair in body["other"]["source_reasons"]} == {"unmapped", "Unknown"}


@pytest.mark.parametrize("area", ["laboratories", "facilities"])
def test_fixed_registration_bounds_nulls_empty_locations_and_lab_filter(cd4_api, area):
    reject(cd4_api, "48HRS", stamp="2026-10-01", analysis="2026-08-01", authorised="2026-09-01")
    reject(cd4_api, "OLD48", stamp="2026-10-31T23:59:59", analysis=None, authorised=None)
    reject(cd4_api, "48HRS", stamp="2026-11-01")
    reject(cd4_api, "48HRS", stamp=None)
    reject(cd4_api, "COA", stamp="2025-01-01", province="Maputo", lab="LAB2")
    reject(cd4_api, None, None)
    reject(cd4_api, "   ", "  ")
    response = get(cd4_api, URL.format(area=area))
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert len(body) == 2 and sum(row["total"] for row in body) == 2
    zero = next(row for row in body if row["total"] == 0)
    assert zero["rejection_group"] == "unknown" and zero["source_reasons"] == []
    assert zero["rejection_code"] == zero["rejection_reason"] == "Unknown"
    if area == "laboratories":
        filtered = get(cd4_api, URL.format(area=area), lab_code="LAB2").get_json()
        assert len(filtered) == 1 and filtered[0]["total"] == 0


@pytest.mark.parametrize("area", ["laboratories", "facilities"])
def test_geography_filters_and_default_grouping(cd4_api, area):
    reject(cd4_api, "COA", province="Niassa")
    reject(cd4_api, "CLOT", province="Maputo", lab="LAB2", district="Other district", facility="Other centre")
    cd4_api.sqlserver_connection.exec_driver_sql("UPDATE dbo.CD4 SET testingProvinceName='Tete', TestingDistrictName='Lab district' WHERE TestingFacilityCode='LAB1'")
    path = URL.format(area=area)
    assert sum(row["total"] for row in get(cd4_api, path, province=" ").get_json()) == 2
    province = "Tete" if area == "laboratories" else "Niassa"
    body = get(cd4_api, path, province=province).get_json()
    assert len(body) == 1 and body[0]["total"] == 1
    if area == "facilities":
        assert body[0]["district"] == "District"
        body = get(cd4_api, path, province=province, district="District").get_json()
        assert body[0]["health_facility"] == "Health Centre"
    assert get(cd4_api, path, province="Niassa' OR 1=1 --").get_json() == []


def test_existing_jwt_inactive_account_and_ad_permission_before_reporting(cd4_api):
    reject(cd4_api, "COA")
    path = URL.format(area="laboratories")
    assert cd4_api.test_client().get(path).status_code == 401
    denied = clerk_headers("sql-cd4", dashboards=["vl"])
    assert get(cd4_api, path, headers=denied).status_code == 403
    assert get(cd4_api, path).status_code == 200
    User.query.filter_by(user_id="sql-cd4").update({User.is_active: False})
    db.session.commit()
    assert get(cd4_api, path).status_code == 401
