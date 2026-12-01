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
    {}, {"interval_dates": "bad"}, {"interval_dates": "2026-02-30,2026-03-01"},
    {"interval_dates": "2026-10-31,2026-10-01"}, {"interval_dates": "2025-01-01,2026-10-31"},
    {"interval_dates": RANGE, "age_group": "unknown"},
    {"interval_dates": RANGE, "disaggregation": "yes"},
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
    assert params.provinces == ("Maputo",) and params.group_by == "district"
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


def test_cd4_swagger_documents_both_routes_and_no_patient_route():
    from tools.check_api_contract import create_contract_app
    app = create_contract_app()
    spec = app.test_client().get("/apispec_1.json").get_json()
    for url, _ in ENDPOINTS:
        operation = spec["paths"][url]["get"]
        assert set(operation["responses"]) >= {"200", "400", "401", "403", "500"}
        assert operation["responses"]["200"]["schema"]["$ref"] == "#/definitions/AdCd4Summary"
    assert spec["parameters"]["AdIntervalDates"]["required"] is True
    assert app.test_client().get("/hiv/ad/patients/by_name/").status_code == 404
