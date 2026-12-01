"""Check route/Swagger parity and documented access policy without opening SQL.

Run python -m tools.check_api_contract before merging a new domain. This checks
documentation and policy classification; it does not replace HTTP authorization
tests, business parity tests or native SQL Server validation.
"""
import argparse
import json
import re

from flask import Flask
from flask_restful import Api
from flasgger import Swagger

from utilities.api_version import API_VERSION
from utilities.permissions import KNOWN_DASHBOARDS, Permissions, claim_allows_request
from utilities.route_registry import register_api_routes
from utilities.swagger import build_swagger_template

HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete"})
NON_BEARER = frozenset({("/auth/login", "post"), ("/auth/clerk", "post")})
RETIRED_PATHS = ("/auth/users", "/auth/create", "/auth/update", "/auth/delete")


def create_contract_app():
    """Use the production registration list without db.init_app or app.py."""
    app = Flask(__name__)
    app.config["TESTING"] = True
    register_api_routes(Api(app))
    Swagger(app, template=build_swagger_template())
    return app


def registered_operations(app):
    operations = set()
    for rule in app.url_map.iter_rules():
        if rule.endpoint in {"static", "root"} or rule.endpoint.startswith("flasgger."):
            continue
        path = re.sub(r"<(?:(?:[^:<>]+):)?([^<>]+)>", r"{\1}", rule.rule)
        operations.update((path, method.lower()) for method in rule.methods
                          if method.lower() in HTTP_METHODS)
    return operations


def _local_references(value):
    if isinstance(value, dict):
        if isinstance(value.get("$ref"), str) and value["$ref"].startswith("#/"):
            yield value["$ref"]
        for child in value.values():
            yield from _local_references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _local_references(child)


def audit_spec(app, spec):
    """Return actionable contract issues without response data or credentials."""
    issues = []
    registered = registered_operations(app)
    documented = {(path, method) for path, entry in spec.get("paths", {}).items()
                  for method in entry if method in HTTP_METHODS}
    if not registered:
        issues.append("No API operations registered")
    for path, method in sorted(registered - documented):
        issues.append(f"Undocumented operation: {method.upper()} {path}")
    for path, method in sorted(documented - registered):
        issues.append(f"Unregistered operation: {method.upper()} {path}")
    if spec.get("info", {}).get("version") != API_VERSION:
        issues.append("Swagger version differs from API_VERSION")
    full_permissions = Permissions(dashboards=KNOWN_DASHBOARDS, patient_data=True, admin=True)
    for path, method in sorted(registered & documented):
        operation = spec["paths"][path][method]
        security = operation.get("security", spec.get("security"))
        if (path, method) in NON_BEARER:
            if security != []:
                issues.append(f"Credential/Svix operation must not require Bearer: {path}")
        elif security != [{"Bearer": []}]:
            issues.append(f"Missing Bearer documentation: {method.upper()} {path}")
        if not path.startswith("/auth/") and not claim_allows_request(
            full_permissions, path, method.upper(), {},
        ):
            issues.append(f"No enforced access policy: {method.upper()} {path}")
        if path in RETIRED_PATHS and "410" not in operation.get("responses", {}):
            issues.append(f"Missing enforced-mode 410: {path}")
        if path in RETIRED_PATHS and "422" not in operation.get("responses", {}):
            issues.append(f"Missing legacy JWT 422: {path}")
        if (path.startswith("/usage/") or path == "/admin/audit") and "500" not in operation.get("responses", {}):
            issues.append(f"Missing server error documentation: {path}")
    webhook = spec.get("paths", {}).get("/auth/clerk", {}).get("post", {})
    headers = {item.get("name") for item in webhook.get("parameters", [])
               if item.get("in") == "header" and item.get("required") is True}
    if not {"svix-id", "svix-timestamp", "svix-signature"}.issubset(headers):
        issues.append("Missing required Svix headers in webhook documentation")
    for reference in sorted(set(_local_references(spec))):
        try:
            resolved = spec
            for component in reference[2:].split("/"):
                resolved = resolved[component.replace("~1", "/").replace("~0", "~")]
        except (KeyError, TypeError):
            issues.append(f"Unresolved Swagger reference: {reference}")
    return issues


def check_contract(app=None):
    app = create_contract_app() if app is None else app
    client = app.test_client()
    response = client.get("/apispec_1.json")
    ui = client.get("/apidocs/")
    if response.status_code != 200 or ui.status_code != 200:
        return {"ok": False, "issues": ["Swagger JSON/UI must both return HTTP 200"]}
    spec = response.get_json()
    issues = audit_spec(app, spec)
    return {"ok": not issues, "version": API_VERSION,
            "operations": len(registered_operations(app)), "paths": len(spec.get("paths", {})),
            "issues": issues}


def main(argv=None):
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args(argv)
    try:
        result = check_contract()
    except Exception as exc:
        # No exception messages: imports/configuration can contain credentials.
        print(json.dumps({"ok": False, "error_type": type(exc).__name__}))
        return 1
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
