"""Shared preflight checks for migration metadata and verified session claims."""
from copy import deepcopy

from utilities.permissions import KNOWN_DASHBOARDS

PERMISSION_KEYS = ("dashboards", "patientData", "admin")


def permission_issues(section):
    """Strict rollout schema; empty dashboards/false flags are valid explicit restrictions."""
    if not isinstance(section, dict):
        return ("permissions_not_an_object",)
    issues = []
    dashboards = section.get("dashboards")
    if not isinstance(dashboards, list):
        issues.append("dashboards_missing_or_invalid")
    elif any(not isinstance(item, str) or item not in KNOWN_DASHBOARDS for item in dashboards):
        issues.append("unknown_dashboard")
    for key in ("patientData", "admin"):
        if not isinstance(section.get(key), bool):
            issues.append(f"{key}_missing_or_invalid")
    return tuple(issues)


def permission_snapshot(metadata):
    """Only the managed keys, so unrelated metadata is never copied back to Clerk."""
    return {key: deepcopy(metadata[key]) for key in PERMISSION_KEYS if key in metadata}


def users_app(environment="cdr"):
    """An operator app bound only to users; no clinical binds or production app startup."""
    from flask import Flask
    from configs.paths import get_sqlalchemy_binds
    from db.database import db

    app = Flask(__name__)
    app.config["SQLALCHEMY_BINDS"] = get_sqlalchemy_binds(environment, bind_keys=["users"])
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    return app
