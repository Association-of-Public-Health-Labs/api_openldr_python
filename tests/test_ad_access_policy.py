"""AD policy through real JWTs/accounts and test-only routes, never API placeholders."""
from datetime import datetime
import io
from unittest.mock import Mock

from flask import Flask
from flask_jwt_extended import JWTManager, create_access_token
import pytest

from auth.user_model import User
from configs import paths
from db.database import db
from tests.test_token_verification import ISSUER, TB_ORIGIN, make_clerk_token, make_jwks
from tools import check_clerk_token, migrate_permissions
from tools.permission_readiness import permission_issues
from usage.models import PatientAccessLog
from utilities import report_cache, token_verification as tv
from utilities.controller_helpers import run_reporting_endpoint
from utilities.permissions import Permissions, claim_allows_request, dashboard_for_path, parse_claim

PATHS = (
    "/hiv/ad/cd4/summary/indicators/", "/hiv/ad/tblam/summary/indicators/",
    "/hiv/ad/crag/summary/indicators/", "/hiv/ad/summary/testing_cascade/",
)
PATIENTS = "/hiv/ad/patients/by_name/"
ROLES = ("ad", "global", "Admin", "vl", "dpi", "tb_gx", "tb_cl", "user")


@pytest.fixture
def probe(monkeypatch):
    app = Flask(__name__)
    app.config.update(TESTING=True, SECRET_KEY="synthetic-ad-probe",
                      JWT_SECRET_KEY="synthetic-ad-probe-jwt-key-at-least-32-bytes",
                      SQLALCHEMY_BINDS={"users": "sqlite:///:memory:"},
                      SQLALCHEMY_TRACK_MODIFICATIONS=False, REPORT_CACHE_ENABLED=False,
                      PERMISSIONS_ENFORCED=True)
    JWTManager(app)
    db.init_app(app)
    monkeypatch.setattr(paths, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(paths, "CLERK_AUTHORIZED_PARTIES", TB_ORIGIN)
    monkeypatch.setattr(paths, "API_SERVICE_ACCOUNTS", "ad-probe-reader")
    monkeypatch.setattr(tv, "_clerk_jwks", tv.JwksCache(make_jwks))

    def refuse_network(*args, **kwargs):
        raise AssertionError("AD policy tests must not contact external services")

    monkeypatch.setattr("requests.sessions.Session.request", refuse_network)
    app.query_probe = Mock(return_value=[{"synthetic": True}])
    for number, path in enumerate((*PATHS, PATIENTS)):
        app.add_url_rule(path, endpoint=f"probe_{number}",
                         view_func=lambda: run_reporting_endpoint(lambda: {}, app.query_probe))
    with app.app_context():
        db.create_all(bind_key="users")
    try:
        yield app
    finally:
        with app.app_context():
            db.session.remove()
            db.engines["users"].dispose()


def account(app, role="ad", user_id="synthetic-ad", username="synthetic-ad"):
    with app.app_context():
        now = datetime(2026, 1, 1)
        db.session.add(User(user_id=user_id, user_name=username, first_name="Synthetic",
                            last_name="AD", password="unused", role=role, start_date=now,
                            updated_at=now, is_active=True))
        db.session.commit()
    return user_id


def headers(uid, dashboards=("ad",), *, patient=False, admin=False):
    return {"Authorization": "Bearer " + make_clerk_token(sub=uid, openldr={
        "dashboards": list(dashboards), "patientData": patient, "admin": admin,
    })}


@pytest.mark.parametrize("enforced", [False, True])
@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("url", PATHS)
def test_ad_uses_selected_authority_before_service(probe, enforced, role, url):
    uid = account(probe, role)
    probe.config["PERMISSIONS_ENFORCED"] = enforced
    allowed = enforced or role in {"ad", "global", "Admin"}
    response = probe.test_client().get(url, headers=headers(uid))
    assert response.status_code == (200 if allowed else 403)
    assert probe.query_probe.call_count == int(allowed)


@pytest.mark.parametrize("role", ["ad", "global", "Admin"])
@pytest.mark.parametrize("dashboards", [(), ("vl",), ("eid",), ("tb",)])
def test_clerk_requires_explicit_ad_even_for_local_admin(probe, role, dashboards):
    uid = account(probe, role)
    assert probe.test_client().get(PATHS[0], headers=headers(uid, dashboards, admin=True)).status_code == 403
    probe.query_probe.assert_not_called()


@pytest.mark.parametrize("dashboard", [False, True])
@pytest.mark.parametrize("patient", [False, True])
@pytest.mark.parametrize("admin", [False, True])
def test_ad_patient_and_admin_capabilities_are_independent(probe, dashboard, patient, admin):
    uid = account(probe, "Admin")
    response = probe.test_client().get(PATIENTS, headers=headers(uid, ("ad",) if dashboard else (),
                                                               patient=patient, admin=admin))
    assert response.status_code == (200 if dashboard and patient else 403)
    with probe.app_context():
        entries = PatientAccessLog.query.all()
        assert len(entries) == int(dashboard and patient)
        if entries:
            assert (entries[0].dashboard, entries[0].endpoint, entries[0].row_count) == ("ad", PATIENTS, 1)


@pytest.mark.parametrize("enforced", [False, True])
@pytest.mark.parametrize("role", ["ad", "global", "Admin"])
def test_services_have_no_ad_grant_in_either_mode(probe, enforced, role):
    username = "ad-probe-reader"
    uid = account(probe, role, "svc-" + username, username)
    probe.config["PERMISSIONS_ENFORCED"] = enforced
    with probe.app_context():
        token = create_access_token(identity=uid, additional_claims={"user_name": username,
                                    "openldr": {"dashboards": ["ad"], "admin": True}})
    assert probe.test_client().get(PATHS[0], headers={"Authorization": "Bearer " + token}).status_code == 403
    probe.query_probe.assert_not_called()


@pytest.mark.parametrize("enforced", [False, True])
def test_deactivation_refuses_previous_clerk_and_api_tokens(probe, enforced):
    uid = account(probe)
    probe.config["PERMISSIONS_ENFORCED"] = enforced
    clerk = headers(uid)
    with probe.app_context():
        api = {"Authorization": "Bearer " + create_access_token(identity=uid)}
    client = probe.test_client()
    assert client.get(PATHS[0], headers=clerk).status_code == 200
    assert client.get(PATHS[0], headers=api).status_code == (401 if enforced else 200)
    with probe.app_context():
        db.session.get(User, uid).is_active = False
        db.session.commit()
    probe.query_probe.reset_mock()
    for token in (clerk, api):
        assert client.get(PATHS[0], headers=token).status_code == 401
    probe.query_probe.assert_not_called()
    other = account(probe, user_id="synthetic-active-control")
    assert client.get(PATHS[0], headers=headers(other)).status_code == 200


@pytest.mark.parametrize("enforced", [False, True])
def test_ad_requires_verified_token_and_existing_account(probe, enforced):
    probe.config["PERMISSIONS_ENFORCED"] = enforced
    for supplied in ({}, {"Authorization": "Bearer malformed"}, headers("synthetic-missing-account")):
        assert probe.test_client().get(PATHS[0], headers=supplied).status_code == 401
    probe.query_probe.assert_not_called()


@pytest.mark.parametrize("enforced", [False, True])
def test_ad_checks_account_and_permission_before_cached_data(probe, enforced, monkeypatch, tmp_path):
    uid = account(probe)
    probe.config.update(PERMISSIONS_ENFORCED=enforced, REPORT_CACHE_ENABLED=True)
    # Test-only opt-in; AD is not added to production cache prefixes in AD-02.
    monkeypatch.setattr(report_cache, "CACHED_PREFIXES", report_cache.CACHED_PREFIXES + ("/hiv/ad/",))
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path))
    key = {"path": PATHS[0], "window": report_cache.YEAR, "params": {}}
    report_cache.write(key, [{"total": 7}])
    client = probe.test_client()
    args = {"interval_dates": report_cache.window_param(report_cache.YEAR)}
    response = client.get(PATHS[0], headers=headers(uid), query_string=args)
    assert response.status_code == 200 and response.headers["X-Report-Cache"] == "HIT"
    probe.query_probe.assert_not_called()
    if enforced:
        denied = client.get(PATHS[0], headers=headers(uid, ("vl",)), query_string=args)
        assert denied.status_code == 403 and "X-Report-Cache" not in denied.headers
    with probe.app_context():
        db.session.get(User, uid).is_active = False
        db.session.commit()
    with monkeypatch.context() as guard:
        read = Mock(side_effect=AssertionError("Inactive account must not reach cache"))
        guard.setattr(report_cache, "read", read)
        assert client.get(PATHS[0], headers=headers(uid), query_string=args).status_code == 401
        read.assert_not_called()


def test_ad_prefix_boundaries_and_explicit_claim_values():
    for path in PATHS:
        assert dashboard_for_path(path) == "ad"
        assert not claim_allows_request(Permissions(frozenset({"ad"}), service=True), path, "GET", {})
        assert not claim_allows_request(Permissions(frozenset({"ad"})), path, "POST", {})
    for path in ("/hiv/ad-other/x", "/hiv/advanced/x", "/hiv/adx"):
        assert dashboard_for_path(path) is None
        assert not claim_allows_request(Permissions(frozenset({"ad"})), path, "GET", {})
    assert parse_claim({"openldr": {"dashboards": ["ad", "AD", "crag", "cd4", "tblam"]}}).dashboards == frozenset({"ad"})


def test_ad_shared_helpers_do_not_grant_other_domains_or_administration():
    ad = Permissions(frozenset({"ad"}))
    assert claim_allows_request(ad, "/dict/facilities/", "GET", {})
    assert claim_allows_request(ad, "/hiv/send-suggestion", "POST", {})
    for path, method in (("/hiv/vl/summary/x", "GET"), ("/hiv/eid/x", "GET"),
                         ("/tb/gx/x", "GET"), ("/tb/cultura/x", "GET"),
                         ("/hiv/vl/send-suggestion", "POST"), ("/tb/send-suggestion", "POST"),
                         ("/usage/summary", "GET"), ("/admin/audit", "POST")):
        assert not claim_allows_request(ad, path, method, {})


@pytest.mark.parametrize("role", ["ad", "global", "Admin"])
def test_initial_migration_never_grants_ad_automatically(role):
    user = {"id": "synthetic-ad", "public_metadata": {"locale": "pt"}}
    accounts = {user["id"]: migrate_permissions.LocalAccount(role, True)}
    [change] = migrate_permissions.plan_changes([user], accounts, set())
    assert change.public_metadata["dashboards"] == ["vl", "eid", "tb"]
    section = {"dashboards": ["ad"], "patientData": False, "admin": False}
    user["public_metadata"].update(section)
    assert permission_issues(section) == ()
    assert migrate_permissions.review_users([user], accounts)[0][1] == "ready"
    assert migrate_permissions.plan_changes([user], accounts, set()) == []
    assert user["public_metadata"] == {"locale": "pt", **section}


@pytest.mark.parametrize("dashboards,expected", [(["ad"], 0), (["vl"], 1)])
def test_operator_token_check_can_require_ad_without_exposing_token(probe, dashboards, expected, capsys):
    token = make_clerk_token(openldr={"dashboards": dashboards, "patientData": False, "admin": False})
    result = check_clerk_token.main(["--permissions", "--require-dashboard", "ad"], stdin=io.StringIO(token))
    assert result == expected
    assert token not in capsys.readouterr().out
