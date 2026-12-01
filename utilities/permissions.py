"""
Per-dashboard permissions for API requests.

Clerk session tokens carry an ``openldr`` claim, e.g.
``{"dashboards": ["vl", "tb"], "patientData": true, "admin": false}``. The gate in
``utilities.controller_helpers.authenticate_request`` turns it into ``g.permissions`` and, only when
``PERMISSIONS_ENFORCED`` is on, authorizes requests independently of the stored legacy role.
The caller's local account must still exist and be active.
"""
import os
from dataclasses import dataclass

from flask import current_app, g

from configs import paths

# Service grants are explicit and independent of human dashboard capabilities.
# Adding a domain must never silently broaden existing service accounts.
SERVICE_DASHBOARDS = frozenset({"vl", "eid", "tb"})
KNOWN_DASHBOARDS = frozenset({"vl", "eid", "tb", "ad"})

# Match whole path components; unassigned subdivisions have no implicit access.
_DASHBOARD_PREFIXES = (
    ("/hiv/vl", "vl"),
    ("/hiv/eid", "eid"),
    ("/hiv/ad", "ad"),
    ("/tb/gx", "tb"),
    ("/tb/cultura", "tb"),
)
_READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_SUGGESTION_DASHBOARDS = {
    "/hiv/send-suggestion": frozenset({"vl", "eid", "ad"}),
    "/hiv/vl/send-suggestion": frozenset({"vl"}),
    "/hiv/eid/send-suggestion": frozenset({"eid"}),
    "/tb/send-suggestion": frozenset({"tb"}),
    "/tb/gx/send-suggestion": frozenset({"tb"}),
    "/tb/cultura/send-suggestion": frozenset({"tb"}),
}
_ADMIN_REPORT_PATHS = frozenset({
    "/usage/summary", "/usage/active_users_by_month", "/usage/by_dashboard",
    "/usage/top_users", "/usage/top_pages", "/usage/patient_access",
})
_TB_FACILITY_PREFIXES = ("/tb/gx/facilities/", "/tb/gx/laboratories/")


@dataclass(frozen=True)
class Permissions:
    dashboards: frozenset = frozenset()
    patient_data: bool = False
    admin: bool = False
    service: bool = False


NO_PERMISSIONS = Permissions()


def permissions_enforced():
    """``PERMISSIONS_ENFORCED`` in the app config wins (tests); otherwise the environment. Only ``1`` is on."""
    flag = current_app.config.get("PERMISSIONS_ENFORCED")
    if flag is not None:
        return flag in (True, "1")
    return os.environ.get("PERMISSIONS_ENFORCED") == "1"


def service_account_names():
    """The user_name values listed in ``API_SERVICE_ACCOUNTS`` (comma separated); empty when unset."""
    raw = paths.API_SERVICE_ACCOUNTS or ""
    return frozenset(name.strip() for name in raw.split(",") if name.strip())


def parse_claim(claims):
    """Parse ``openldr`` capabilities independently; malformed values never grant their capability."""
    section = claims.get("openldr") if isinstance(claims, dict) else None
    if not isinstance(section, dict):
        return NO_PERMISSIONS
    raw = section.get("dashboards")
    dashboards = (
        frozenset(d for d in raw if isinstance(d, str) and d in KNOWN_DASHBOARDS)
        if isinstance(raw, (list, tuple))
        else frozenset()
    )
    return Permissions(
        dashboards=dashboards,
        patient_data=section.get("patientData") is True,
        admin=section.get("admin") is True,
    )


def permissions_for_token(claims):
    """
    Clerk tokens carry ``iss`` and are read through ``parse_claim``. API tokens (HS256) have no
    ``iss`` and can't forge it without our secret: the signed ``user_name`` of a listed service
    account is a service candidate (no patient rows, no admin); the controller additionally binds
    it to its active ``svc-NAME`` row. Any other API token gets no permissions.
    """
    if not isinstance(claims, dict):
        return NO_PERMISSIONS
    if claims.get("iss"):
        return parse_claim(claims)
    name = claims.get("user_name")
    if isinstance(name, str) and name in service_account_names():
        return Permissions(dashboards=SERVICE_DASHBOARDS, service=True)
    return NO_PERMISSIONS


def dashboard_for_path(path):
    """The dashboard that owns a request path, or None outside known domains."""
    for prefix, dashboard in _DASHBOARD_PREFIXES:
        if path == prefix or path.startswith(prefix + "/"):
            return dashboard
    if path.rstrip("/") == "/tb/send-suggestion":
        return "tb"
    return None


def _values(args, name):
    """Non-empty query values, whether represented as strings or lists."""
    raw = args.get(name)
    items = raw if isinstance(raw, (list, tuple)) else [raw]
    return [str(value).strip() for value in items if value is not None and str(value).strip()]


def is_patient_request(path, args):
    """Shared authorization/audit classification, including TB health-facility drill-downs."""
    if "patients" in path.strip("/").split("/"):
        return True
    if not path.startswith(_TB_FACILITY_PREFIXES):
        return False
    if _values(args, "health_facility"):
        return True
    return (
        "health_facility" in [value.lower() for value in _values(args, "facility_type")]
        and not _values(args, "province") and not _values(args, "district")
    )


def claim_allows_request(permissions, path, method, query_args):
    """Explicit route/method policy for the enforced mode; unknown namespaces fail closed.

    Shared dictionaries require any assigned dashboard. Suggestions and page views are human
    writes; the controllers also validate their body. Service tokens only read reports and
    dictionaries. Admin and patient access are independent capabilities.
    """
    route = path.rstrip("/")
    if route in _ADMIN_REPORT_PATHS:
        return method in _READ_METHODS and permissions.admin and not permissions.service
    if route == "/admin/audit":
        return method == "POST" and permissions.admin and not permissions.service
    if route == "/usage/events":
        return method == "POST" and bool(permissions.dashboards) and not permissions.service
    if route in _SUGGESTION_DASHBOARDS:
        return (
            method == "POST" and not permissions.service
            and bool(permissions.dashboards & _SUGGESTION_DASHBOARDS[route])
        )
    if method not in _READ_METHODS:
        return False
    if route == "/dict" or route.startswith("/dict/"):
        return bool(permissions.dashboards)
    dashboard = dashboard_for_path(path)
    if dashboard is None or dashboard not in permissions.dashboards:
        return False
    if permissions.service and dashboard not in SERVICE_DASHBOARDS:
        return False
    if is_patient_request(path, query_args):
        return permissions.patient_data and not permissions.service
    return True


def current_permissions():
    return getattr(g, "permissions", None) or NO_PERMISSIONS


def forbidden_response():
    return {"status": "error", "code": 403, "message": "Forbidden"}, 403


def patient_access_role(user):
    """
    The role string the patient-row checks compare with ``"Admin"``.

    Flag off: the DB role, ``"Unknown"`` when there is no user. Flag on: ``"Admin"`` for a token
    with ``patientData``, else ``"User"``; the DB user (possibly None) is ignored.
    """
    if permissions_enforced():
        return "Admin" if current_permissions().patient_data else "User"
    return user.role if user else "Unknown"


def require_admin_claim():
    """
    None when the caller may use the admin endpoints, else the 403 response. Checks the ``admin`` claim
    whatever ``PERMISSIONS_ENFORCED`` says, and refuses service tokens. Call it after ``authenticate_request``.
    """
    permissions = current_permissions()
    if permissions.service or not permissions.admin:
        return forbidden_response()
    return None
