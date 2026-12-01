"""AD-02 JWT policy/account/audit on real SQL, using test-only reporting routes."""
from datetime import datetime
from unittest.mock import Mock

from flask_jwt_extended import create_access_token
import pytest

from auth.user_model import User
from db.database import db
from tests.test_sqlserver_auth_usage import add_account, clerk_headers, sqlserver_api
from usage.models import PatientAccessLog, UsageEvent
from utilities.controller_helpers import run_reporting_endpoint

REPORT = "/hiv/ad/cd4/summary/indicators/"
PATIENT = "/hiv/ad/patients/by_name/"


@pytest.mark.parametrize("enforced", [False, True])
def test_sqlserver_ad_claims_services_deactivation_usage_and_audit(sqlserver_api, enforced):
    app = sqlserver_api
    app.config["PERMISSIONS_ENFORCED"] = enforced
    query = Mock(return_value=[{"synthetic": True}])
    for index, path in enumerate((REPORT, PATIENT)):
        app.add_url_rule(path, endpoint=f"ad_sql_probe_{index}",
                         view_func=lambda: run_reporting_endpoint(lambda: {}, query))
    add_account("sql-ad", "ad")
    add_account("sql-ad-admin", "Admin")
    add_account("svc-sqlserver-service", "Admin", username="sqlserver-service")
    client = app.test_client()
    token = clerk_headers("sql-ad", dashboards=["ad"])
    assert client.get(REPORT, headers=token).status_code == 200
    assert client.get(REPORT, headers=clerk_headers("sql-ad", dashboards=["vl"])).status_code == (403 if enforced else 200)
    admin = clerk_headers("sql-ad-admin", dashboards=["ad"], admin=True, patientData=True)
    assert client.get(PATIENT, headers=admin).status_code == 200
    entry = PatientAccessLog.query.filter_by(user_id="sql-ad-admin").one()
    assert (entry.dashboard, entry.endpoint, entry.row_count) == ("ad", PATIENT, 1)

    assert client.post("/usage/events", headers=token, json={"dashboard": "ad", "page": "/cd4"}).status_code == 204
    event = UsageEvent.query.filter_by(user_id="sql-ad", dashboard="ad").one()
    event.occurred_at = datetime(2026, 11, 1)
    db.session.commit()
    response = client.get("/usage/summary/", headers=admin,
                          query_string={"dashboard": "ad", "interval_dates": "2026-11-01,2026-11-30"})
    assert response.status_code == 200 and response.get_json()["active_users"] == 1
    with app.app_context():
        service = create_access_token(identity="svc-sqlserver-service", additional_claims={"user_name": "sqlserver-service"})
        personal = create_access_token(identity="sql-ad")
    query.reset_mock()
    assert client.get(REPORT, headers={"Authorization": "Bearer " + service}).status_code == 403
    query.assert_not_called()
    personal_headers = {"Authorization": "Bearer " + personal}
    assert client.get(REPORT, headers=personal_headers).status_code == (401 if enforced else 200)
    db.session.get(User, "sql-ad").is_active = False
    db.session.commit()
    query.reset_mock()
    for old_token in (token, personal_headers):
        assert client.get(REPORT, headers=old_token).status_code == 401
    query.assert_not_called()
    assert client.get(REPORT, headers=admin).status_code == 200
    # Inactivation preserves existing usage and audit references.
    assert db.session.get(User, "sql-ad") is not None
    assert UsageEvent.query.filter_by(user_id="sql-ad", dashboard="ad").count() == 1
    assert PatientAccessLog.query.filter_by(user_id="sql-ad-admin", dashboard="ad").count() == 1
