"""Real persisted accounts and signed JWTs across both authorization modes.

Only report queries, mail delivery and tracking writers are replaced. No live
Clerk, SQL Server or SMTP service is used.
"""
from unittest.mock import Mock, patch

import pytest
from flask_jwt_extended import create_access_token

from auth.user_model import User
from configs import paths
from db.database import db
from usage.models import PatientAccessLog
from tests.test_dashboard_roles import DICT_ENDPOINTS, REPORTS
from tests.test_token_verification import ISSUER, TB_ORIGIN, make_clerk_token, make_jwks
from utilities import report_cache, token_verification as tv
from utilities.controller_helpers import run_reporting_endpoint

ROLES = ["global", "vl", "dpi", "tb_gx", "tb_cl", "ad", "user", "Admin"]
PATIENTS = [
    ("vl", "/hiv/vl/patients/by_name/"),
    ("eid", "/hiv/eid/patients/by_name/"),
    ("tb", "/tb/gx/patients/by_name/"),
]
DASHBOARD = {"vl": "vl", "dpi": "eid", "tb_gx": "tb", "tb_cl": "tb"}


@pytest.fixture(autouse=True)
def isolated_permissions(app, monkeypatch):
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", True)
    monkeypatch.setattr(paths, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(paths, "CLERK_AUTHORIZED_PARTIES", TB_ORIGIN)
    monkeypatch.setattr(paths, "API_SERVICE_ACCOUNTS", "reader")
    monkeypatch.setattr(tv, "_clerk_jwks", tv.JwksCache(make_jwks))

    def no_network(*args, **kwargs):
        raise AssertionError("Permission tests must not contact external services")

    monkeypatch.setattr("requests.sessions.Session.request", no_network)


def clerk_headers(user_id, dashboards=(), *, patient=False, admin=False):
    token = make_clerk_token(sub=user_id, openldr={
        "dashboards": list(dashboards), "patientData": patient, "admin": admin,
    })
    return {"Authorization": "Bearer " + token}


@pytest.mark.parametrize("enforced", [False, True])
@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("division,url,service", REPORTS)
def test_report_policy_uses_the_selected_authority(
        app, client, persisted_user, monkeypatch, enforced, role, division, url, service):
    uid = persisted_user(role=role)
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", enforced)
    headers = clerk_headers(uid, [DASHBOARD[division]])
    allowed = enforced or role in {division, "global", "Admin"}
    with patch(service, return_value=[{"total": 7}]) as query:
        response = client.get(url, headers=headers)
    assert response.status_code == (200 if allowed else 403)
    assert query.call_count == int(allowed)
    with app.app_context():
        assert db.session.get(User, uid).role == role  # Requests do not migrate local roles.


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("dashboard,url", PATIENTS)
@pytest.mark.parametrize("patient", [False, True])
def test_patient_permission_is_independent_of_local_admin(
        client, persisted_user, role, dashboard, url, patient):
    uid = persisted_user(role=role)
    # A missing name returns 400 only after the real service's authorization gate.
    response = client.get(url, headers=clerk_headers(uid, [dashboard], patient=patient))
    assert response.status_code == (400 if patient else 403)


@pytest.mark.parametrize("dashboard,url", PATIENTS)
def test_patient_permission_alone_does_not_grant_a_dashboard(client, persisted_user, dashboard, url):
    uid = persisted_user(role="Admin")
    response = client.get(url, headers=clerk_headers(uid, [], patient=True, admin=True))
    assert response.status_code == 403


@pytest.mark.parametrize("patient,expected", [(False, 403), (True, 200)])
def test_patient_response_and_audit_use_the_same_authorization(app, client, persisted_user, patient, expected):
    uid = persisted_user(role="global")
    target = "hiv.vl.controllers.vl_controller_patients.get_patients_by_name_service"
    with patch(target, return_value={"data": [{"synthetic": True}], "page": 1}) as query:
        response = client.get(PATIENTS[0][1], headers=clerk_headers(uid, ["vl"], patient=patient),
                              query_string={"name": "SYNTHETIC_FILTER"})
    assert response.status_code == expected
    assert query.call_count == int(patient)
    with app.app_context():
        rows = PatientAccessLog.query.filter_by(user_id=uid).all()
        assert len(rows) == int(patient)
        if rows:
            assert (rows[0].endpoint, rows[0].dashboard, rows[0].row_count) == (PATIENTS[0][1], "vl", 1)
        PatientAccessLog.query.filter_by(user_id=uid).delete()
        db.session.commit()


@pytest.mark.parametrize("args,expected", [
    ({"health_facility": "X"}, 403),
    ({"facility_type": "health_facility"}, 403),
    ({"facility_type": "health_facility", "province": "X"}, 200),
    ({"facility_type": "health_facility", "district": "X"}, 200),
])
def test_tb_patient_drill_down_is_blocked_before_the_service(client, persisted_user, args, expected):
    uid = persisted_user(role="global")
    _, url, service = REPORTS[2]
    with patch(service, return_value=[]) as query:
        response = client.get(url, headers=clerk_headers(uid, ["tb"]), query_string=args)
    assert response.status_code == expected
    assert query.call_count == int(expected == 200)


@pytest.mark.parametrize("division,url,service", REPORTS)
@pytest.mark.parametrize("claim", [None, "invalid", {}, {"dashboards": "vl"}, {"dashboards": ["ad", 7]}])
def test_bad_or_missing_claims_never_fall_back_to_local_admin(
        client, persisted_user, division, url, service, claim):
    uid = persisted_user(role="Admin")
    headers = {"Authorization": "Bearer " + make_clerk_token(sub=uid, openldr=claim)}
    with patch(service, return_value=[]) as query:
        assert client.get(url, headers=headers).status_code == 403
    query.assert_not_called()


@pytest.mark.parametrize("url,service", DICT_ENDPOINTS)
@pytest.mark.parametrize("dashboards,expected", [([], 403), (["eid"], 200)])
def test_shared_dictionaries_require_an_assigned_claim_dashboard(
        client, persisted_user, url, service, dashboards, expected):
    uid = persisted_user(role="user")
    with patch(service, return_value=[]):
        assert client.get(url, headers=clerk_headers(uid, dashboards)).status_code == expected


@pytest.mark.parametrize("url,allowed", [
    ("/hiv/send-suggestion", True), ("/hiv/vl/send-suggestion", True),
    ("/hiv/eid/send-suggestion", False), ("/tb/send-suggestion", False),
    ("/tb/gx/send-suggestion", False), ("/tb/cultura/send-suggestion", False),
])
def test_suggestions_follow_the_claim_dashboard(client, persisted_user, url, allowed):
    uid = persisted_user(role="user")
    with patch("suggestions.controller.send_suggestion") as send:
        response = client.post(url + "?duvida=true", headers=clerk_headers(uid, ["vl"]),
                               json={"content": "synthetic", "reportTitle": "test"})
    assert response.status_code == (200 if allowed else 403)
    assert send.call_count == int(allowed)


@pytest.mark.parametrize("patient,admin,expected", [(True, False, 403), (False, True, 200)])
def test_admin_reports_require_admin_not_patient_permission(
        client, persisted_user, patient, admin, expected):
    uid = persisted_user(role="user")
    with patch("usage.controller.reports.summary", return_value={"active_users": 0}):
        response = client.get("/usage/summary/", headers=clerk_headers(uid, [], patient=patient, admin=admin),
                              query_string={"interval_dates": "2026-11-01,2026-11-30"})
    assert response.status_code == expected


@pytest.mark.parametrize("enforced", [False, True])
@pytest.mark.parametrize("state", ["inactive", "missing"])
def test_account_state_precedes_a_cached_report(
        app, client, persisted_user, monkeypatch, tmp_path, enforced, state):
    uid = persisted_user(role="global")
    control = persisted_user(role="global")
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", enforced)
    monkeypatch.setitem(app.config, "REPORT_CACHE_ENABLED", True)
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path))
    _, url, service = REPORTS[0]
    headers = clerk_headers(uid, ["vl"])
    key = {"path": url, "window": report_cache.YEAR, "params": {}}
    report_cache.write(key, [{"total": 17}])
    args = {"interval_dates": report_cache.window_param(report_cache.YEAR)}
    assert client.get(url, headers=headers, query_string=args).headers["X-Report-Cache"] == "HIT"
    with app.app_context():
        query = User.query.filter_by(user_id=uid)
        query.update({"is_active": False}) if state == "inactive" else query.delete()
        db.session.commit()
    with patch(service) as query:
        rejected = client.get(url, headers=headers, query_string=args)
        other = client.get(url, headers=clerk_headers(control, ["vl"]), query_string=args)
    assert rejected.status_code == 401 and "X-Report-Cache" not in rejected.headers
    assert other.status_code == 200 and other.headers["X-Report-Cache"] == "HIT"
    query.assert_not_called()


@pytest.fixture
def service_headers(app, persisted_user):
    uid = persisted_user(role="Admin", user_id="svc-reader")
    with app.app_context():
        User.query.filter_by(user_id=uid).update({"user_name": "reader"})
        db.session.commit()
        token = create_access_token(identity=uid, additional_claims={
            "user_name": "reader", "openldr": {"admin": True, "patientData": True},
        })
    return {"Authorization": "Bearer " + token}


@pytest.mark.parametrize("division,url,service", REPORTS)
def test_service_reads_reports_even_if_its_local_role_changes(client, service_headers, division, url, service):
    with patch(service, return_value=[]):
        assert client.get(url, headers=service_headers).status_code == 200


def test_service_can_read_shared_dictionary(client, service_headers):
    url, service = DICT_ENDPOINTS[0]
    with patch(service, return_value=[]):
        assert client.get(url, headers=service_headers).status_code == 200


def test_service_token_is_revoked_by_local_deactivation(app, client, service_headers):
    _, url, service = REPORTS[0]
    with patch(service, return_value=[]) as query:
        assert client.get(url, headers=service_headers).status_code == 200
        with app.app_context():
            User.query.filter_by(user_id="svc-reader").update({"is_active": False})
            db.session.commit()
        assert client.get(url, headers=service_headers).status_code == 401
    assert query.call_count == 1


@pytest.mark.parametrize("method,url,body", [
    ("get", "/hiv/vl/patients/by_name/", None),
    ("get", "/tb/gx/laboratories/registered_samples/?health_facility=X", None),
    ("get", "/usage/summary/?interval_dates=2026-11-01,2026-11-30", None),
    ("post", "/usage/events", {"dashboard": "vl", "page": "/lab"}),
    ("post", "/admin/audit", {"action": "test", "target_user_id": "synthetic"}),
    ("post", "/hiv/vl/send-suggestion?duvida=true", {}),
])
def test_service_is_read_only_even_with_admin_fields(client, service_headers, method, url, body):
    with patch("usage.controller.record_page_view") as event, \
         patch("usage.controller.record_admin_action") as audit, \
         patch("suggestions.controller.send_suggestion") as send:
        response = getattr(client, method)(url, headers=service_headers, json=body)
    assert response.status_code == 403
    event.assert_not_called()
    audit.assert_not_called()
    send.assert_not_called()


def test_allowlisted_name_does_not_turn_a_personal_jwt_into_a_service_token(app, client, persisted_user):
    uid = persisted_user(role="global")
    with app.app_context():
        token = create_access_token(identity=uid, additional_claims={"user_name": "reader"})
    _, url, service = REPORTS[0]
    with patch(service, return_value=[]) as query:
        assert client.get(url, headers={"Authorization": "Bearer " + token}).status_code == 401
    query.assert_not_called()


@pytest.mark.parametrize("url,method", [
    ("/hiv/ad/summary/indicators/", "GET"), ("/tb/unknown/", "GET"),
    ("/usage/unclassified/", "GET"), ("/admin/audit/other/", "POST"),
    ("/hiv/vl/summary/anything/", "POST"), ("/dict/new/", "POST"),
])
def test_unknown_namespaces_and_unapproved_writes_fail_closed(app, persisted_user, url, method):
    uid = persisted_user(role="Admin")
    service = Mock(return_value=[])
    headers = clerk_headers(uid, ["vl", "eid", "tb"], patient=True, admin=True)
    with app.test_request_context(url, method=method, headers=headers):
        result = run_reporting_endpoint(lambda: {}, service)
    assert result[1] == 403
    service.assert_not_called()
