"""Operator rollout regressions: synthetic Clerk responses and SQLite only."""
from copy import deepcopy

import pytest

from tools import migrate_permissions as mp
from tools import permission_readiness as readiness
from tests.test_migrate_permissions import FakeHttp, FakeResponse, accounts, clerk_user

API = "https://clerk.test/v1"
VALID = {"dashboards": ["vl"], "patientData": False, "admin": False}


def execute(http, local=None, apply=True, admins=(), grants=()):
    return mp.run(http, API, "sk_never_print", accounts(http.users) if local is None else local,
                  set(admins), apply, grant_emails=grants)


@pytest.mark.parametrize("state,expected", [
    (None, "missing_local_account"), (False, "inactive_local_account"),
])
def test_absent_and_inactive_sql_accounts_never_receive_permissions(state, expected, capsys):
    http = FakeHttp([clerk_user("u1", "a@x.org")])
    local = {} if state is None else {"u1": mp.LocalAccount("Admin", state)}
    assert execute(http, local, admins=["a@x.org"]) == (3 if state is None else 0)
    assert http.patches == []
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize("field", ["banned", "locked"])
def test_clerk_blocked_account_receives_neither_initial_nor_admin_grant(field):
    user = clerk_user("u1", "a@x.org")
    user[field] = True
    http = FakeHttp([user])
    assert execute(http) == 0
    assert http.patches == []
    http.users[0]["public_metadata"] = deepcopy(VALID)
    assert execute(http, grants=["a@x.org"]) == 3
    assert http.patches == []


@pytest.mark.parametrize("metadata", [
    {"admin": False}, {"admin": None}, {"patientData": False}, {"dashboards": []},
    {"dashboards": ["vl"]}, {"dashboards": "vl"}, [], False,
    {"dashboards": ["epts"], "patientData": True, "admin": True},
    {"dashboards": ["vl"], "patientData": 1, "admin": False},
])
def test_partial_invalid_and_explicit_false_keys_are_never_repaired(metadata):
    http = FakeHttp([clerk_user("u1", "a@x.org", metadata)])
    assert execute(http, admins=["a@x.org"]) == 3
    assert http.patches == []
    assert http.users[0]["public_metadata"] == metadata


def test_apply_preserves_unrelated_metadata_and_reapply_keeps_revoked_permissions(capsys):
    http = FakeHttp([clerk_user("u1", "a@x.org", {"locale": "pt", "profile": {"team": "A"}})])
    local = {"u1": mp.LocalAccount("user", True)}
    assert execute(http, local, admins=["a@x.org"]) == 0
    assert "legacy_role_preserved" in capsys.readouterr().out
    metadata = http.users[0]["public_metadata"]
    assert metadata["locale"] == "pt" and metadata["profile"] == {"team": "A"}
    metadata.update({"dashboards": [], "patientData": False, "admin": False})
    http.patches.clear()
    assert execute(http, local, admins=["a@x.org"]) == 0
    assert http.patches == []
    assert metadata["dashboards"] == [] and metadata["admin"] is False
    assert local["u1"] == mp.LocalAccount("user", True)


@pytest.mark.parametrize("role", ["user", "invalid-old-role", "admin"])
def test_legacy_role_is_reported_and_never_promoted(role):
    users = [clerk_user("u1", "a@x.org")]
    local = {"u1": mp.LocalAccount(role, True)}
    [(user, state, notes)] = mp.review_users(users, local)
    assert state == "to_migrate" and "legacy_role_preserved" in notes
    [change] = mp.plan_changes(users, local, set())
    assert change.public_metadata["patientData"] is False
    assert local["u1"].role == role


@pytest.mark.parametrize("verification", [None, {}, {"status": "unverified"}, "verified"])
def test_unverified_primary_never_receives_admin(verification):
    user = clerk_user("u1", "a@x.org")
    user["email_addresses"][0]["verification"] = verification
    http = FakeHttp([user])
    assert execute(http, admins=["a@x.org"]) == 3
    assert http.patches[0][1]["public_metadata"]["admin"] is False


def test_duplicate_verified_primary_is_an_admin_blocker():
    users = [clerk_user("u1", "a@x.org"), clerk_user("u2", "A@X.ORG")]
    http = FakeHttp(users)
    assert execute(http, admins=["a@x.org"]) == 3
    assert all(not body["public_metadata"]["admin"] for _, body in http.patches)


@pytest.mark.parametrize("primary_id", [None, "", 42])
def test_missing_primary_identifier_never_falls_back_to_an_address(primary_id):
    user = clerk_user("u1", "a@x.org")
    user["primary_email_address_id"] = primary_id
    user["email_addresses"][0]["id"] = primary_id
    http = FakeHttp([user])
    assert execute(http, admins=["a@x.org"]) == 3
    assert http.patches[0][1]["public_metadata"]["admin"] is False


def test_inventory_summary_includes_admin_review_blockers(capsys):
    http = FakeHttp([clerk_user("u1", "a@x.org")])
    assert execute(http, apply=False, admins=["absent@x.org"]) == 3
    assert "review blockers: 1" in capsys.readouterr().out


def test_explicit_admin_repair_is_previewable_minimal_and_idempotent():
    http = FakeHttp([clerk_user("u1", "a@x.org", {**VALID, "locale": "pt"})])
    assert execute(http, apply=False, grants=["a@x.org"]) == 0
    assert http.patches == []
    assert execute(http, grants=["a@x.org"]) == 0
    assert http.patches[0][1] == {"public_metadata": {"admin": True}}
    http.patches.clear()
    assert execute(http, grants=["a@x.org"]) == 0
    assert http.patches == []
    assert http.users[0]["public_metadata"] == {**VALID, "admin": True, "locale": "pt"}


def test_explicit_admin_for_fresh_account_creates_only_one_write():
    http = FakeHttp([clerk_user("u1", "a@x.org")])
    assert execute(http, grants=["a@x.org"]) == 0
    assert len(http.patches) == 1
    assert http.patches[0][1]["public_metadata"]["admin"] is True


@pytest.mark.parametrize("active", [False, None])
def test_explicit_admin_cannot_activate_or_provision_a_sql_account(active):
    http = FakeHttp([clerk_user("u1", "a@x.org", VALID)])
    local = {} if active is None else {"u1": mp.LocalAccount("Admin", False)}
    assert execute(http, local, grants=["a@x.org"]) == 3
    assert http.patches == []


class ChangingHttp(FakeHttp):
    def __init__(self, users, mutate):
        super().__init__(users)
        self.mutate = mutate

    def get(self, url, headers=None, params=None, **kwargs):
        if params is None:
            self.mutate(self.users[0])
        return super().get(url, headers=headers, params=params, **kwargs)


@pytest.mark.parametrize("mutation", [
    lambda u: u["public_metadata"].update({"admin": False}),
    lambda u: u.update({"banned": True}),
    lambda u: u["email_addresses"][0].update({"email_address": "other@x.org"}),
    lambda u: u["email_addresses"][0].update({"verification": {"status": "unverified"}}),
])
def test_initial_grant_rechecks_permissions_and_admin_identity_before_writing(mutation, capsys):
    http = ChangingHttp([clerk_user("u1", "a@x.org")], mutation)
    assert execute(http, admins=["a@x.org"]) == 1
    assert http.patches == []
    output = capsys.readouterr()
    assert "sk_never_print" not in output.out + output.err


def test_admin_repair_rechecks_snapshot_before_writing():
    http = ChangingHttp([clerk_user("u1", "a@x.org", VALID)],
                        lambda u: u["public_metadata"].update({"dashboards": []}))
    assert execute(http, grants=["a@x.org"]) == 1
    assert http.patches == []


def test_unrelated_concurrent_metadata_change_is_preserved():
    http = ChangingHttp([clerk_user("u1", "a@x.org", {"locale": "pt"})],
                        lambda u: u["public_metadata"].update({"locale": "en", "new": "value"}))
    assert execute(http) == 0
    assert http.users[0]["public_metadata"]["locale"] == "en"
    assert http.users[0]["public_metadata"]["new"] == "value"


@pytest.mark.parametrize("body", [{"data": []}, [None], [{"id": ""}], [{"id": "u1"}, {"id": "u1"}]])
def test_invalid_inventory_fails_before_any_write(body, capsys):
    http = FakeHttp([])
    http.get = lambda *a, **kw: FakeResponse(200, body)
    assert execute(http) == 2
    assert http.patches == []
    assert "sk_never_print" not in capsys.readouterr().err


def test_inventory_failure_hides_exception_details(capsys):
    http = FakeHttp([])
    def fail(*args, **kwargs):
        raise RuntimeError("sk_never_print https://private.example")
    http.get = fail
    assert execute(http) == 2
    out = capsys.readouterr()
    assert "sk_never_print" not in out.out + out.err


def test_local_inventory_reads_status_including_inactive_without_writes(app, persisted_user):
    from auth.user_model import User
    from db.database import db
    active = persisted_user(role="user")
    inactive = persisted_user(role="vl")
    with app.app_context():
        User.query.filter_by(user_id=inactive).update({"is_active": False})
        db.session.commit()
    snapshot = mp.load_db_accounts(app=app)
    assert snapshot[active] == mp.LocalAccount("user", True)
    assert snapshot[inactive] == mp.LocalAccount("vl", False)


def test_operator_app_initializes_only_the_users_bind(monkeypatch):
    from configs import paths
    from db.database import db
    calls = []
    def binds(environment, bind_keys):
        calls.append((environment, bind_keys))
        return {"users": "sqlite:///:memory:"}
    monkeypatch.setattr(paths, "get_sqlalchemy_binds", binds)
    operator_app = readiness.users_app("local")
    assert calls == [("local", ["users"])]
    with operator_app.app_context():
        assert set(db.engines) == {"users"}
        from auth.user_model import User
        User.__table__.create(db.engines["users"])
    assert mp.load_db_accounts(app=operator_app) == {}


@pytest.mark.parametrize("name", ["a" * 47, None, 42])
def test_service_name_must_fit_sql_primary_key_before_opening_database(monkeypatch, name):
    from tools import create_service_account as tool
    monkeypatch.setattr(tool, "users_app", lambda: pytest.fail("Database must not be opened"))
    with pytest.raises(ValueError):
        tool.validate_name(name)
    assert tool.main([name]) == 2


def test_longest_service_name_fits_nvarchars():
    from tools.create_service_account import build_service_account
    _, row = build_service_account("a" * 46)
    assert len(row.user_id) == 50


@pytest.mark.parametrize("enforced", [False, True])
def test_signed_clerk_lifecycle_with_permission_migration_and_deactivation(
        app, client, persisted_user, monkeypatch, enforced):
    """Real HTTP handlers, persisted accounts and signed tokens; only remote I/O is replaced."""
    import json
    from unittest.mock import patch
    from auth.user_model import User, UserLogs
    from configs import paths
    from db.database import db
    from tests.test_clerk_webhook import signed_post
    from tests.test_token_verification import ISSUER, make_clerk_token, make_jwks
    from tests.test_webhook_verification import SECRET
    from utilities import token_verification as tv

    uid = "user_rollout_lifecycle"
    control = persisted_user(role="global")
    profile = clerk_user(uid, "synthetic@example.test")
    profile.update({"first_name": "Ana", "last_name": "Teste", "role": "Admin",
                    "unsafe_metadata": {"role": "Admin", "admin": True},
                    "public_metadata": {"role": "Admin"}})
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", enforced)
    monkeypatch.setattr(paths, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(paths, "CLERK_AUTHORIZED_PARTIES", None)
    monkeypatch.setattr(paths, "CLERK_WEBHOOK_SECRET_KEY", SECRET)
    monkeypatch.setattr(paths, "API_SERVICE_ACCOUNTS", "")
    monkeypatch.setattr(tv, "_clerk_jwks", tv.JwksCache(make_jwks))
    monkeypatch.setattr("auth.auth_controller._fetch_clerk_user", lambda user_id: deepcopy(profile))

    try:
        response = signed_post(client, {"type": "user.created", "data": {"id": uid}})
        assert response.status_code == 200, response.data
        with app.app_context():
            row = db.session.get(User, uid)
            assert row.role == "global" and row.is_active is True
            original_password = row.password
            row.role = "user" if enforced else "vl"
            assigned_role = row.role
            db.session.commit()
        remote = FakeHttp([profile])
        local = mp.load_db_accounts(app=app)
        assert execute(remote, local) == 0
        permissions = remote.users[0]["public_metadata"]
        assert permissions["admin"] is False and permissions["patientData"] is False
        header = {"Authorization": "Bearer " + make_clerk_token(sub=uid, openldr=permissions)}
        control_header = {"Authorization": "Bearer " + make_clerk_token(sub=control, openldr=VALID)}
        report = "/hiv/vl/summary/tat_by_month/"
        with patch("hiv.vl.controllers.vl_controller_summary.tat_service_by_month", return_value=[]):
            assert client.get(report, headers=header).status_code == 200
            profile["first_name"] = "AnaActualizada"
            assert signed_post(client, {"type": "user.updated", "data": {"id": uid}}).status_code == 200
            with app.app_context():
                row = db.session.get(User, uid)
                assert (row.role, row.password, row.is_active) == (assigned_role, original_password, True)
                assert row.first_name == "AnaActualizada"
                prior_history = UserLogs.query.filter_by(user_id=uid).count()
            deletion = {"type": "user.deleted", "data": {"id": uid}}
            assert signed_post(client, deletion).status_code == 200
            with app.app_context():
                row = db.session.get(User, uid)
                assert row is not None and row.is_active is False
                deactivated_at = row.updated_at
                events = UserLogs.query.filter_by(user_id=uid, log_type="user_deactivated").all()
                assert len(events) == 1
                event = json.loads(events[0].log_details)
                assert event["actor_id"] == "clerk" and event["target_user_id"] == uid
                assert UserLogs.query.filter_by(user_id=uid).count() == prior_history + 1
            assert signed_post(client, deletion).status_code == 200
            # A cached report cannot let the previous JWT bypass the fresh SQL check.
            assert client.get(report, headers=header).status_code == 401
            assert client.get(report, headers=control_header).status_code == 200
            with app.app_context():
                assert db.session.get(User, uid).updated_at == deactivated_at
                assert UserLogs.query.filter_by(user_id=uid, log_type="user_deactivated").count() == 1
            # Operational lookups exclude tombstones, so profile sync rejects this account.
            assert signed_post(client, {"type": "user.updated", "data": {"id": uid}}).status_code == 404
            with app.app_context():
                row = db.session.get(User, uid)
                assert (row.role, row.password, row.is_active) == (assigned_role, original_password, False)
    finally:
        with app.app_context():
            db.session.rollback()
            UserLogs.query.filter_by(user_id=uid).delete()
            User.query.filter_by(user_id=uid).delete()
            db.session.commit()


def test_service_creation_uses_users_app_and_does_not_reactivate_an_existing_account(
        app, client, monkeypatch, capsys):
    from auth.user_model import User, UserLogs
    from configs import paths
    from db.database import db
    from tools import create_service_account as tool
    uid, name = "svc-rollout-service", "rollout-service"
    monkeypatch.setattr(tool, "users_app", lambda: app)
    monkeypatch.setitem(app.config, "PERMISSIONS_ENFORCED", True)
    monkeypatch.setattr(paths, "API_SERVICE_ACCOUNTS", name)
    try:
        assert tool.main([name]) == 0
        secret = capsys.readouterr().out.splitlines()[1]
        response = client.post("/auth/login", json={"username": name, "password": secret})
        assert response.status_code == 200
        with app.app_context():
            row = db.session.get(User, uid)
            row.is_active = False
            original_hash = row.password
            db.session.commit()
        assert tool.main([name]) == 1
        assert "nothing was changed" in capsys.readouterr().err
        assert client.post("/auth/login", json={"username": name, "password": secret}).status_code == 401
        with app.app_context():
            row = db.session.get(User, uid)
            assert row.is_active is False and row.password == original_hash
    finally:
        with app.app_context():
            db.session.rollback()
            UserLogs.query.filter_by(user_id=uid).delete()
            User.query.filter_by(user_id=uid).delete()
            db.session.commit()
