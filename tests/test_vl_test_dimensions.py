"""Additive VL grouped-test route contracts and SQL statement properties."""
from unittest.mock import patch
import pytest
from configs import paths
from tests.test_token_verification import ISSUER, TB_ORIGIN, make_clerk_token, make_jwks
from utilities import token_verification as tv
from tests.hiv.sql_capture import captured_queries
from sqlalchemy.dialects.mssql import pyodbc

AREAS = (("summary", "summary", "summary"), ("facilities", "facility", "facility"), ("laboratories", "laboratory", "laboratory"))
REPORTS = [(area, module, prefix, dimension) for area,module,prefix in AREAS for dimension in ("specimen_type", "equipment")]


@pytest.fixture(autouse=True)
def configure(app,monkeypatch):
    monkeypatch.setitem(app.config,"PERMISSIONS_ENFORCED",True)
    monkeypatch.setitem(app.config,"REPORT_CACHE_ENABLED",False)
    monkeypatch.setattr(paths,"CLERK_ISSUER",ISSUER)
    monkeypatch.setattr(paths,"CLERK_AUTHORIZED_PARTIES",TB_ORIGIN)
    monkeypatch.setattr(tv,"_clerk_jwks",tv.JwksCache(make_jwks))
    monkeypatch.setattr("requests.sessions.Session.request",lambda *a,**k:pytest.fail("No external HTTP"))


def bearer(uid, dashboards=("vl",)):
    return {"Authorization":"Bearer "+make_clerk_token(sub=uid,openldr={"dashboards":list(dashboards)})}


@pytest.mark.parametrize("area,module,prefix,dimension",REPORTS)
@pytest.mark.parametrize("enforced",[False,True])
def test_new_vl_reports_obey_auth_and_preserve_request_response_pipeline(app,client,persisted_user,monkeypatch,area,module,prefix,dimension,enforced):
    monkeypatch.setitem(app.config,"PERMISSIONS_ENFORCED",enforced)
    uid=persisted_user(role="vl")
    target="hiv.vl.controllers.vl_controller_"+module+"."+prefix+"_tested_samples_by_"+dimension+"_service"
    url="/hiv/vl/"+area+"/tested_samples_by_"+dimension+"/"
    with patch(target,return_value=[]) as service:
        assert client.get(url).status_code==401
        assert client.get(url,headers=bearer(uid)).status_code==200
        service.assert_called_once()
        assert service.call_args.args[0]["user_id"]==uid
    if enforced:
        with patch(target) as service:
            assert client.get(url,headers=bearer(uid,("ad",))).status_code==403
            service.assert_not_called()


@pytest.mark.parametrize("area,module,prefix,dimension",REPORTS)
def test_grouped_vl_errors_hide_source_and_credentials(client,persisted_user,area,module,prefix,dimension,caplog):
    uid=persisted_user(role="vl")
    target="hiv.vl.controllers.vl_controller_"+module+"."+prefix+"_tested_samples_by_"+dimension+"_service"
    with patch(target,side_effect=RuntimeError("synthetic-sensitive-sql-value")):
        response=client.get("/hiv/vl/"+area+"/tested_samples_by_"+dimension+"/",headers=bearer(uid))
    assert response.status_code==500
    assert "synthetic-sensitive-sql-value" not in response.get_data(as_text=True)+caplog.text


def test_vl_dimension_swagger_documents_every_route_and_group_schema():
    from tools.check_api_contract import create_contract_app
    spec=create_contract_app().test_client().get('/apispec_1.json').get_json()
    for area,module,prefix,dimension in REPORTS:
        op=spec["paths"]["/hiv/vl/"+area+"/tested_samples_by_"+dimension+"/"]["get"]
        assert set(op["responses"])>={"200","400","401","403","500"}
        schema="VlTestsBySpecimenType" if dimension=="specimen_type" else "VlTestsByEquipment"
        assert op["responses"]["200"]["schema"]["$ref"]=="#/definitions/"+schema
        assert spec["definitions"][schema]["type"]=="array"


@pytest.mark.parametrize("dimension",["specimen", "equipment"])
def test_actual_pyodbc_grouping_has_only_static_mapping_literals(app,dimension):
    from hiv.vl.services.vl_test_dimensions import grouped_test_counts_service
    with app.app_context(),captured_queries() as queries:
        assert grouped_test_counts_service({"interval_dates":["2026-10-01,2026-10-31"],"province":["synthetic' bound"]},scope="summary",dimension=dimension)==[]
    assert len(queries)==1
    compiled=queries[0].statement.compile(dialect=pyodbc.dialect(paramstyle="qmark"))
    sql=' '.join(str(compiled).split())
    assert '?' not in sql.rsplit(' GROUP BY ',1)[1].split(' ORDER BY ',1)[0]
    assert "synthetic' bound" not in sql
