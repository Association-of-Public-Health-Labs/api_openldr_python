import json
import logging

from db.database import db
from usage.models import AdminAuditLog, PatientAccessLog, UsageEvent
from utilities.permissions import dashboard_for_path, is_patient_request

logger = logging.getLogger(__name__)

PAGE_MAX_LENGTH = 250


def clean_page(page):
    """The path only: no query string or fragment, trimmed, cut to the column width."""
    return page.split("?", 1)[0].split("#", 1)[0].strip()[:PAGE_MAX_LENGTH]


def record_page_view(user_id, dashboard, page):
    """Store one page view. Tracking never breaks the caller, so a failure is logged and swallowed."""
    try:
        db.session.add(UsageEvent(user_id=user_id, dashboard=dashboard, page=clean_page(page)))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error("Could not record page view for dashboard %s (%s)", dashboard, type(exc).__name__)


def count_rows(result):
    if isinstance(result, dict) and isinstance(result.get("data"), (list, tuple)):
        return len(result["data"])
    return len(result) if isinstance(result, (list, tuple)) else 0


def log_patient_access(user_id, path, row_count):
    """
    Store that a user opened patient rows: who, which dashboard and endpoint, how many rows. Never the
    query string, so search terms stay out. A failed write is logged at error level and swallowed:
    a users-database problem must not stop lab staff looking up a result.
    """
    try:
        db.session.add(PatientAccessLog(
            user_id=user_id,
            dashboard=dashboard_for_path(path) or "",
            endpoint=clean_page(path),
            row_count=row_count,
        ))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error("Could not write patient access log for dashboard %s (%s)",
                     dashboard_for_path(path) or "unknown", type(exc).__name__)


def record_admin_action(actor_user_id, action, target_user_id, changes=None):
    """Store one administrative change. ``changes`` is any JSON value, kept as text. Errors propagate: an audit write must not fail silently."""
    entry = AdminAuditLog(
        actor_user_id=actor_user_id,
        action=action,
        target_user_id=target_user_id,
        changes=None if changes is None else json.dumps(changes),
    )
    try:
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return entry.id
