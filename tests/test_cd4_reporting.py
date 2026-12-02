"""Published production-style CD4 reports: minimal requests and fixed policies."""
from unittest.mock import patch
import pytest
from hiv.ad.cd4.services.cd4_common import parse_params
from tests.test_cd4_api import configure, bearer, RANGE

BASE_REPORTS = ("registered_samples", "tested_samples", "validated_samples", "rejected_samples")
SPLITS = ("tested_samples_by_gender", "tested_samples_by_age", "tested_samples_by_specimen_type",
          "tested_samples_by_cd4_range", "rejection_reasons", "tat")
REPORTS = [(scope, name + suffix) for scope in ("summary", "facilities", "laboratories")
           for name in BASE_REPORTS for suffix in ("", "_by_month")]
REPORTS += [(scope, name) for scope in ("facilities", "laboratories") for name in SPLITS]
REPORTS += [("summary", "low_cd4_by_province")]


@pytest.mark.parametrize("scope,name", REPORTS)
def test_each_published_report_authorizes_before_clinical_query(app, client, persisted_user, monkeypatch, scope, name):
    module = "laboratory" if scope == "laboratories" else scope
    target = "hiv.ad.cd4.services.cd4_services_" + module + "." + name + "_service"
    url = "/hiv/ad/cd4/" + scope + "/" + name + "/"
    uid = persisted_user(role="ad")
    with patch(target, return_value=[]) as service:
        assert client.get(url).status_code == 401
        assert client.get(url, headers=bearer(uid, ("vl",))).status_code == 403
        service.assert_not_called()
        assert client.get(url, headers=bearer(uid)).status_code == 200
        assert service.call_count == 1
        monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", False)
        assert client.get(url, headers=bearer(uid)).status_code == 200


@pytest.mark.parametrize("name", ["date_basis", "test_date_basis", "age_group", "facility_type", "disaggregation"])
def test_removed_selectors_rejected_before_any_source_query(client, persisted_user, name):
    uid = persisted_user(role="ad")
    for path in ("summary/indicators", "summary/registered_samples", "facilities/tested_samples", "laboratories/tested_samples"):
        response = client.get("/hiv/ad/cd4/" + path + "/", headers=bearer(uid), query_string={name: "analysis"})
        assert response.status_code == 400


def test_blank_and_repeated_location_values_are_absent_filters():
    for values in ({}, {"province": [""]}, {"province": [" ", ",", ""]}):
        assert parse_params(values).provinces == ()
        assert parse_params(values).group_by == "province"
    p = parse_params({"province": [" Maputo,Niassa ", "Maputo"], "district": ["District"]})
    assert p.provinces == ("Maputo", "Niassa") and p.group_by == "health_facility"


def test_swagger_lists_exact_minimal_filters_and_every_report():
    from tools.check_api_contract import create_contract_app
    app = create_contract_app()
    spec = app.test_client().get("/apispec_1.json").get_json()
    from utilities.api_version import API_VERSION
    assert spec["info"]["version"] == API_VERSION
    for scope,name in REPORTS:
        op = spec["paths"]["/hiv/ad/cd4/"+scope+"/"+name+"/"]["get"]
        parameters = [spec["parameters"][p["$ref"].split("/")[-1]]["name"] if "$ref" in p else p["name"] for p in op["parameters"]]
        assert set(parameters) == {"interval_dates", "province", "district", "health_facility"} | ({"lab_code"} if scope=="laboratories" else set())
        assert set(op["responses"]) >= {"200", "400", "401", "403", "500"}
    for selector in ("AdTestDateBasis", "AdPatientDateBasis", "AdAgeGroup"):
        assert selector not in spec["parameters"]
