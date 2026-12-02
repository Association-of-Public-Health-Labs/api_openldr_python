"""New CD4 aggregates executed on real SQL Server 2014, never clinical DBs."""
from datetime import datetime
import pytest
from hiv.ad.cd4.models.cd4 import cd4_data
from tests.test_sqlserver_cd4_api import cd4_api, sqlserver_api, add, get
from tests.test_cd4_reporting import REPORTS

PREFIX = "/hiv/ad/cd4/"


def sample(app, patient, result, stamp="2026-10-10", *, province="Niassa", lab="LAB1", **kwargs):
    add(app, patient, result, stamp, province=province, **kwargs)
    app.sqlserver_connection.exec_driver_sql("""UPDATE dbo.CD4 SET TestingFacilityCode=?, TestingFacilityName=?,
        testingProvinceName=?, TestingDistrictName='Testing district', HL7SexCode='F',
        LIMSSpecimenSourceCode='WB', HL7SpecimenSourceCode='BLD', LIMSSpecimenSourceDesc='Whole blood'
        WHERE id=(SELECT MAX(id) FROM dbo.CD4);""", (lab, "Laboratory " + lab, province))


@pytest.mark.parametrize("scope,name", REPORTS)
def test_every_actual_report_compiles_counts_and_preserves_empty_locations(cd4_api, scope, name):
    sample(cd4_api, "private-synthetic-patient", "100")
    sample(cd4_api, "private-empty-location", "200", "2025-01-01", province="Maputo", lab="LAB2")
    response = get(cd4_api, PREFIX + scope + "/" + name + "/")
    assert response.status_code == 200, response.data
    body = response.get_json()
    assert isinstance(body, list) and len(body) == 2
    if scope == "laboratories":
        assert {r["testing_facility_code"] for r in body} == {"LAB1", "LAB2"}
    else:
        assert {r["province"] for r in body} == {"Niassa", "Maputo"}
    expected = 0 if name.startswith("rejected") or name=="rejection_reasons" else 1
    assert sum(r["total"] for r in body) == expected
    assert "private-" not in response.get_data(as_text=True)


@pytest.mark.parametrize("scope", ["summary", "facilities", "laboratories"])
def test_registration_analysis_and_validation_have_fixed_independent_windows(cd4_api, scope):
    sample(cd4_api, "different-dates", "199", "2026-08-31T23:59:59", analysis="2026-09-30T23:59:59", authorised="2026-10-31T23:59:59")
    for report,month,expected_field in (("registered_samples", "08", "registered"), ("tested_samples", "09", "tested"), ("validated_samples", "10", "validated")):
        dates="2026-"+month+"-01,2026-"+month+("-31" if month in {"08","10"} else "-30")
        body=get(cd4_api,PREFIX+scope+"/"+report+"/",dates).get_json()
        assert sum(r[expected_field] for r in body)==1
        body=get(cd4_api,PREFIX+scope+"/"+report+"/").get_json()
        assert sum(r[expected_field] for r in body)==(1 if month=="10" else 0)


def test_blank_province_default_and_automatic_drilldown(cd4_api):
    sample(cd4_api,"one","100",province="Niassa")
    sample(cd4_api,"two","200",province="Maputo")
    for province in (None,"", " "):
        body=get(cd4_api,PREFIX+"facilities/tested_samples/",**({"province":province} if province is not None else {})).get_json()
        assert {row["requesting_facility"] for row in body}=={"Niassa","Maputo"}
    body=get(cd4_api,PREFIX+"facilities/tested_samples/",province="Niassa").get_json()
    assert len(body)==1 and body[0]["requesting_facility"]=="District"
    body=get(cd4_api,PREFIX+"facilities/tested_samples/",province="Niassa",district="District").get_json()
    assert body[0]["requesting_facility"]=="Health Centre"
    assert get(cd4_api,PREFIX+"facilities/tested_samples/",health_facility="US1").get_json()==[]
    assert len(get(cd4_api,PREFIX+"laboratories/tested_samples/",lab_code="LAB1").get_json())==1


def test_source_rows_not_patients_final_result_cutoff_and_no_fallback(cd4_api):
    for patient,value in (("same","0"),("same","199.9999"),(None,"200"),("invalid","<200"),("negative","-1"),("no-final",None)):
        sample(cd4_api,patient,value)
    sample(cd4_api,"rejected","100",rejected=True)
    body=get(cd4_api,PREFIX+"facilities/tested_samples/").get_json()[0]
    assert (body["total"],body["result_available"],body["low_cd4"],body["not_low_cd4"],body["rejected"])==(7,3,2,1,1)
    assert body["low_cd4_percent"]==66.67
    assert (body["total_null"],body["invalid_result"])==(1,2)
    ranges=get(cd4_api,PREFIX+"facilities/tested_samples_by_cd4_range/").get_json()
    assert {r["cd4_range"]:r["total"] for r in ranges}=={"0-99":1,"100-199":1,"200-349":1,"Unavailable":4}
    rejection=get(cd4_api,PREFIX+"facilities/rejected_samples/").get_json()[0]
    assert rejection["total"]==1 and rejection["registered"]==7 and rejection["rejection_percent"]==14.29


def test_age_sex_specimen_and_rejection_reason_groups(cd4_api):
    for patient,age in (("young",14),("adult",15),("elder",50),("unknown",None)):
        sample(cd4_api,patient,"100",age=age)
    ages=get(cd4_api,PREFIX+"facilities/tested_samples_by_age/").get_json()
    assert {r["age_group"] for r in ages}=={"0-14","15-24","50+","Unknown"}
    sexes=get(cd4_api,PREFIX+"laboratories/tested_samples_by_gender/").get_json()
    assert sexes[0]["sex"]=="F" and sexes[0]["total"]==4
    specimen=get(cd4_api,PREFIX+"facilities/tested_samples_by_specimen_type/").get_json()[0]
    assert (specimen["specimen_type"],specimen["specimen_code"],specimen["hl7_specimen_code"],specimen["total"])==("Whole blood","WB","BLD",4)
    sample(cd4_api,"rejected","100",rejected=True)
    reasons=get(cd4_api,PREFIX+"laboratories/rejection_reasons/").get_json()
    assert reasons[0]["rejection_group"]=="other" and reasons[0]["total"]==1
    assert reasons[0]["source_reasons"]==[{"rejection_code":"R", "rejection_reason":"Unknown", "total":1}]


def test_tat_uses_validation_date_and_excludes_invalid_pairs(cd4_api):
    sample(cd4_api,"chronological","100","2026-09-04",analysis="2026-09-06",authorised="2026-10-01")
    sample(cd4_api,"bad-pair","100","2026-10-01",analysis="2026-09-01",authorised="2026-10-01")
    cd4_api.sqlserver_connection.exec_driver_sql("UPDATE dbo.CD4 SET SpecimenDatetime='20260901',ReceivedDateTime='20260903' WHERE EncryptedPatientID='chronological';")
    body=get(cd4_api,PREFIX+"facilities/tat/").get_json()[0]
    assert body["total"]==2 and body["registration_analysis_count"]==1
    assert body["collection_reception"]==2 and body["reception_registration"]==1 and body["registration_analysis"]==2
    assert body["collection_validation_count"]==1 and body["collection_validation"]==30


def test_monthly_zero_calendar_and_summary_map_labels(cd4_api):
    sample(cd4_api,"one","100","2026-08-01")
    sample(cd4_api,"two","200","2026-10-01")
    body=get(cd4_api,PREFIX+"facilities/tested_samples_by_month/","2026-08-01,2026-10-31").get_json()
    assert [row["total"] for row in body]==[1,0,1]
    assert body[1]["low_cd4_percent"] is None
    body=get(cd4_api,PREFIX+"summary/low_cd4_by_province/").get_json()[0]
    assert body["province"]==body["requesting_facility"]=="Niassa" and body["not_low_cd4"]==1


def test_laboratory_filters_testing_location_and_distinct_summary_retains_all_provinces(cd4_api):
    sample(cd4_api,"one","100",province="Niassa")
    sample(cd4_api,"out-of-period","200","2025-01-01",province="Maputo",lab="LAB2")
    cd4_api.sqlserver_connection.exec_driver_sql("UPDATE dbo.CD4 SET testingProvinceName='Tete' WHERE EncryptedPatientID='one';")
    labs=get(cd4_api,PREFIX+"laboratories/tested_samples/",province="Tete").get_json()
    assert len(labs)==1 and labs[0]["total"]==1
    facilities=get(cd4_api,PREFIX+"facilities/tested_samples/",province="Niassa").get_json()
    assert facilities[0]["total"]==1
    summary=get(cd4_api,PREFIX+"summary/indicators/",province="").get_json()
    assert {r["province"]:r["registered_patients"] for r in summary}=={"Niassa":1,"Maputo":0}
