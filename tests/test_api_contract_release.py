"""Public contract checks: full route inventory, environment and no live I/O."""
from copy import deepcopy
from pathlib import Path
import runpy

import pytest

from tools import check_api_contract as contract
from utilities.api_version import API_VERSION
from utilities.swagger import build_swagger_template, swagger_template


@pytest.fixture(autouse=True)
def no_live_io(monkeypatch):
    def refuse(*args, **kwargs):
        pytest.fail("Contract validation must not contact SQL or external HTTP")
    monkeypatch.setattr("pyodbc.connect", refuse)
    monkeypatch.setattr("requests.sessions.Session.request", refuse)
    monkeypatch.delenv("SWAGGER_HOST", raising=False)
    monkeypatch.delenv("SWAGGER_SCHEMES", raising=False)
    monkeypatch.delenv("OPENLDR_ENV", raising=False)


@pytest.fixture
def contract_app():
    app = contract.create_contract_app()
    app.config["SECRET_KEY"] = "synthetic-contract-test-session-key"
    return app


def test_all_registered_domains_are_documented_without_live_io(contract_app):
    result = contract.check_contract(contract_app)
    assert result["ok"] and result["version"] == API_VERSION
    operations = contract.registered_operations(contract_app)
    assert result["operations"] == len(operations)
    for operation in (("/auth/login", "post"), ("/auth/clerk", "post"),
                      ("/usage/events", "post"), ("/admin/audit", "post"),
                      ("/dict/laboratories/", "get"),
                      ("/tb/cultura/summary/summary_indicators/", "get")):
        assert operation in operations
    assert {"sqlalchemy", "flask-jwt-extended"}.isdisjoint(contract_app.extensions)


def test_production_entrypoint_uses_same_registry_and_swagger_environment(monkeypatch, contract_app):
    from configs import paths
    monkeypatch.setattr(paths, "get_sqlalchemy_binds", lambda domain: {
        name: "sqlite:///:memory:"
        for name in ("vl", "dpi", "ad", "tb", "dict", "users", "reportData")
    })
    monkeypatch.setenv("SQLALCHEMY_DISABLE_POOLING", "true")
    monkeypatch.setenv("SWAGGER_HOST", "api.example.test:9443")
    monkeypatch.setenv("SWAGGER_SCHEMES", "https")
    namespace = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"),
                              run_name="contract_entrypoint_test")
    app = namespace["app"]
    assert contract.registered_operations(app) == contract.registered_operations(contract_app)
    assert not app.debug
    spec = app.test_client().get("/apispec_1.json").get_json()
    assert spec["host"] == "api.example.test:9443" and spec["schemes"] == ["https"]
    assert spec["info"]["version"] == API_VERSION


def test_missing_documentation_and_unclassified_new_domain_fail(contract_app):
    contract_app.add_url_rule("/hiv/unassigned/example/", endpoint="future_example", view_func=lambda: {})
    spec = contract_app.test_client().get("/apispec_1.json").get_json()
    assert "Undocumented operation: GET /hiv/unassigned/example/" in contract.audit_spec(contract_app, spec)
    spec["paths"]["/hiv/unassigned/example/"] = {"get": {"responses": {"200": {"description": "Example"}}}}
    assert "No enforced access policy: GET /hiv/unassigned/example/" in contract.audit_spec(contract_app, spec)


@pytest.mark.parametrize("defect, expected", [
    ("version", "Swagger version differs"),
    ("login", "Credential/Svix operation"),
    ("bearer", "Missing Bearer documentation"),
    ("retired", "Missing enforced-mode 410"),
    ("jwt", "Missing legacy JWT 422"),
    ("server", "Missing server error documentation"),
    ("svix", "Missing required Svix headers"),
    ("ref", "Unresolved Swagger reference"),
    ("ghost", "Unregistered operation"),
])
def test_contract_detects_public_documentation_regressions(contract_app, defect, expected):
    spec = deepcopy(contract_app.test_client().get("/apispec_1.json").get_json())
    if defect == "version":
        spec["info"]["version"] = "stale"
    elif defect == "login":
        spec["paths"]["/auth/login"]["post"].pop("security")
    elif defect == "bearer":
        spec["paths"]["/usage/summary/"]["get"]["security"] = []
    elif defect == "retired":
        spec["paths"]["/auth/delete"]["delete"]["responses"].pop("410")
    elif defect == "jwt":
        spec["paths"]["/auth/delete"]["delete"]["responses"].pop("422")
    elif defect == "server":
        spec["paths"]["/usage/summary/"]["get"]["responses"].pop("500")
    elif defect == "svix":
        spec["paths"]["/auth/clerk"]["post"]["parameters"] = []
    elif defect == "ref":
        spec["definitions"] = {"Broken": {"$ref": "#/definitions/Missing"}}
    else:
        spec["paths"]["/ghost/"] = {"get": {}}
    assert any(expected in issue for issue in contract.audit_spec(contract_app, spec))


@pytest.mark.parametrize("enforced", [False, True])
def test_public_docs_do_not_authorize_protected_data(contract_app, enforced):
    contract_app.config["PERMISSIONS_ENFORCED"] = enforced
    client = contract_app.test_client()
    assert client.get("/apidocs/").status_code == 200
    assert client.get("/apispec_1.json").status_code == 200
    assert client.get("/usage/summary/").status_code == 401
    assert client.get("/hiv/vl/summary/tat_by_month/").status_code == 401
    assert client.get("/hiv/ad/crag/example/").status_code == 404
    if enforced:
        for path, method in (("/auth/users", "GET"), ("/auth/create", "POST"),
                             ("/auth/update", "PUT"), ("/auth/delete", "DELETE")):
            assert client.open(path, method=method).status_code == 410


def test_swagger_defaults_and_overrides_are_isolated(monkeypatch):
    monkeypatch.setattr("utilities.swagger._current_git_branch", lambda: "izi")
    baseline = deepcopy(swagger_template)
    local = build_swagger_template({})
    assert local["host"] == "localhost:5000" and local["schemes"] == ["http", "https"]
    production = build_swagger_template({"SWAGGER_HOST": "api.openldr.org.mz", "SWAGGER_SCHEMES": "https"})
    production["tags"].clear()
    assert production["host"] == "api.openldr.org.mz" and production["schemes"] == ["https"]
    assert swagger_template == baseline and build_swagger_template({}) == local


@pytest.mark.parametrize("host", ["localhost:5000", "127.0.0.1:9001", "[::1]:5000", "dev.openldr.org.mz"])
def test_swagger_accepts_deployment_hosts(host):
    assert build_swagger_template({"SWAGGER_HOST": host})["host"] == host


@pytest.mark.parametrize("host", ["https://api.test", "api.test/path", "user:secret@api.test", "api.test?secret",
                                  "api.test#fragment", "api.test:99999", "api.test:", "bad host",
                                  "@api.test", "api.test#", "api.test?", "api%20test", "api\\test"])
def test_swagger_rejects_urls_and_credentials_without_echoing_them(host):
    with pytest.raises(ValueError) as error:
        build_swagger_template({"SWAGGER_HOST": host})
    assert "SWAGGER_HOST" in str(error.value) and host not in str(error.value)


@pytest.mark.parametrize("schemes", ["ftp", "https,", "https,https", "file,http"])
def test_swagger_rejects_invalid_schemes(schemes):
    with pytest.raises(ValueError, match="SWAGGER_SCHEMES"):
        build_swagger_template({"SWAGGER_SCHEMES": schemes})


def test_contract_cli_returns_failure_without_exception_details(monkeypatch, capsys):
    def fail():
        raise RuntimeError("PWD=synthetic-do-not-print")
    monkeypatch.setattr(contract, "check_contract", fail)
    assert contract.main([]) == 1
    assert "synthetic-do-not-print" not in capsys.readouterr().out
