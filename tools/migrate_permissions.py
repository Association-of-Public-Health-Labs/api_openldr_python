"""Prepare Clerk permissions against active SQL accounts; dry-run unless --apply is explicit.

python -m tools.migrate_permissions --admins admins.txt --db-environment cdr
python -m tools.migrate_permissions --admins admins.txt --db-environment cdr --apply
python -m tools.migrate_permissions --admins admins.txt --grant-admin admin@example.test

Initial grants require an active matching SQL account and no existing permission keys.
Partial/malformed permissions are reported for manual review, never repaired automatically.
Only a unique verified primary email can receive admin. --grant-admin is an explicit repair,
also previewable without --apply. No SQL writes, no activation of PERMISSIONS_ENFORCED.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, field
import sys
from urllib.parse import quote

from auth.roles import CANONICAL_ROLES
from tools.permission_readiness import permission_issues, permission_snapshot, users_app

# Preserve the existing initial rollout. AD requires a separate explicit grant;
# do not derive this list from KNOWN_DASHBOARDS or a user's legacy role.
DASHBOARDS = ["vl", "eid", "tb"]
PAGE_SIZE = 100
HTTP_TIMEOUT = 30


@dataclass(frozen=True)
class LocalAccount:
    role: str
    is_active: bool


@dataclass(frozen=True)
class Change:
    user_id: str
    email: str | None
    public_metadata: dict
    expected_permissions: dict = field(default_factory=dict, repr=False)


def _primary_address(user):
    primary_id = user.get("primary_email_address_id")
    if not isinstance(primary_id, str) or not primary_id:
        return None
    return next((a for a in (user.get("email_addresses") or [])
                 if isinstance(a, dict) and a.get("id") == primary_id), None)


def primary_email(user):
    """Primary address for reporting; a secondary address never authorizes admin."""
    address = _primary_address(user)
    return address.get("email_address") if address else None


def _verified_email(user):
    address = _primary_address(user)
    verification = address.get("verification") if address else None
    if isinstance(verification, dict) and verification.get("status") == "verified":
        email = address.get("email_address")
        return email.strip().lower() if isinstance(email, str) and email.strip() else None
    return None


def _unique_emails(users):
    return {email for email, count in Counter(_verified_email(u) for u in users).items()
            if email and count == 1}


def _metadata(user):
    raw = user.get("public_metadata")
    return {} if raw is None else raw


def _account_status(user, accounts):
    account = accounts.get(user["id"])
    if account is None:
        return "missing_local_account"
    if account.is_active is not True:
        return "inactive_local_account"
    if user.get("banned") or user.get("locked"):
        return "clerk_blocked"
    return None


def review_users(users, accounts):
    """(user, status, notes) with SQL eligibility and intentional restrictions distinguished."""
    reviews = []
    for user in users:
        account = accounts.get(user["id"])
        notes = []
        if account and (account.role == "user" or account.role not in CANONICAL_ROLES):
            notes.append("legacy_role_preserved")
        status = _account_status(user, accounts)
        metadata = _metadata(user)
        if status is None:
            if not isinstance(metadata, dict):
                status = "malformed_permissions"
            elif permission_snapshot(metadata):
                issues = permission_issues(metadata)
                notes.extend(issues)
                status = "malformed_permissions" if issues else (
                    "ready" if metadata["dashboards"] else "restricted")
            else:
                status = "to_migrate"
        reviews.append((user, status, tuple(notes)))
    return reviews


def plan_changes(clerk_users, db_accounts, admin_emails):
    """Initial grants only; any pre-existing permission key preserves the operator's decision."""
    admins = {email.strip().lower() for email in admin_emails}
    unique = _unique_emails(clerk_users)
    changes = []
    for user, status, _ in review_users(clerk_users, db_accounts):
        if status != "to_migrate":
            continue
        email = _verified_email(user)
        changes.append(Change(user["id"], primary_email(user), {
            "dashboards": list(DASHBOARDS),
            "patientData": db_accounts[user["id"]].role == "Admin",
            "admin": bool(email and email in admins and email in unique),
        }))
    return changes


def malformed_users(clerk_users):
    return [u for u in clerk_users if not isinstance(_metadata(u), dict)
            or (permission_snapshot(_metadata(u)) and permission_issues(_metadata(u)))]


def plan_grants(clerk_users, db_accounts, grant_emails):
    """Explicit admin repair: active, fully configured account with unique verified primary email."""
    wanted = {email.strip().lower() for email in grant_emails}
    unique = _unique_emails(clerk_users)
    changes = []
    for user in clerk_users:
        email = _verified_email(user)
        metadata = _metadata(user)
        if (_account_status(user, db_accounts) is not None or email not in wanted
                or email not in unique or permission_issues(metadata) or metadata["admin"]):
            continue
        changes.append(Change(user["id"], primary_email(user), {"admin": True},
                              permission_snapshot(metadata)))
    return changes


def unmatched_admins(clerk_users, admin_emails):
    known = _unique_emails(clerk_users)
    return sorted(email for email in admin_emails if email.strip().lower() not in known)


def read_admins(path):
    with open(path, encoding="utf-8-sig") as handle:
        lines = (line.strip() for line in handle)
        return {line.lower() for line in lines if line and not line.startswith("#")}


def fetch_all_users(http, api_url, secret_key, page_size=PAGE_SIZE):
    if not isinstance(page_size, int) or not 1 <= page_size <= 500:
        raise ValueError("Invalid Clerk page size")
    headers = {"Authorization": f"Bearer {secret_key}"}
    users, offset, seen = [], 0, set()
    while True:
        response = http.get(f"{api_url}/users", headers=headers,
                            params={"limit": page_size, "offset": offset, "order_by": "created_at"},
                            timeout=HTTP_TIMEOUT)
        if response.status_code != 200:
            raise RuntimeError("Clerk user list failed")
        page = response.json()
        if not isinstance(page, list):
            raise ValueError("Invalid Clerk page")
        for user in page:
            uid = user.get("id") if isinstance(user, dict) else None
            if not isinstance(uid, str) or not uid or uid in seen:
                raise ValueError("Invalid or duplicate Clerk identity")
            seen.add(uid)
        users.extend(page)
        if len(page) < page_size:
            return users
        offset += page_size


def run(http, api_url, secret_key, db_accounts, admin_emails, apply,
        page_size=PAGE_SIZE, grant_emails=()):
    """0: planned/applied without blockers; 1: write/conflict; 2: fetch/config; 3: review needed."""
    try:
        users = fetch_all_users(http, api_url, secret_key, page_size=page_size)
    except Exception as exc:
        print(f"FAILED Clerk inventory ({type(exc).__name__})", file=sys.stderr)
        return 2
    reviews = review_users(users, db_accounts)
    changes = plan_changes(users, db_accounts, set(admin_emails) | set(grant_emails))
    changes += plan_grants(users, db_accounts, grant_emails)
    blockers = sum(status in {"missing_local_account", "malformed_permissions"} for _, status, _ in reviews)
    for user, status, notes in reviews:
        account = db_accounts.get(user["id"])
        print(f"{status}: {primary_email(user) or user['id']}; user_id={user['id']}; "
              f"role={account.role if account else '-'}; notes={','.join(notes) or '-'}")
    for email in unmatched_admins(users, set(admin_emails) | set(grant_emails)):
        print(f"WARNING no unique verified primary email: {email}")
        blockers += 1
    for email in {e.strip().lower() for e in grant_emails}:
        if any((c.email or "").strip().lower() == email and c.public_metadata.get("admin") for c in changes):
            continue
        matches = [u for u in users if _verified_email(u) == email]
        if len(matches) == 1 and (_account_status(matches[0], db_accounts) is not None
                or permission_issues(_metadata(matches[0]))):
            print(f"WARNING admin repair ineligible: {email}")
            blockers += 1
    print(f"Clerk users: {len(users)}; planned writes: {len(changes)}; review blockers: {blockers}")
    for key in ("admin", "patientData"):
        print(f"  {key}: {', '.join(sorted(c.email for c in changes if c.public_metadata.get(key) and c.email)) or '-'}")
    if not apply:
        print("Dry run: nothing was written. Use --apply only after reviewing this inventory.")
        return 3 if blockers else 0

    headers = {"Authorization": f"Bearer {secret_key}"}
    failed = written = 0
    for change in changes:
        try:
            url = f"{api_url}/users/{quote(change.user_id, safe='')}"
            response = http.get(url, headers=headers, timeout=HTTP_TIMEOUT)
            current = response.json() if response.status_code == 200 else None
            metadata = _metadata(current) if isinstance(current, dict) else None
            if (not isinstance(current, dict) or current.get("id") != change.user_id
                    or _account_status(current, db_accounts) is not None
                    or not isinstance(metadata, dict)
                    or permission_snapshot(metadata) != change.expected_permissions
                    or (change.expected_permissions and permission_issues(metadata))
                    or (change.public_metadata.get("admin") and (
                        _verified_email(current) != (change.email or "").strip().lower()))):
                raise ValueError("Remote eligibility or permissions changed; review again")
            response = http.patch(url + "/metadata", headers=headers,
                                  json={"public_metadata": change.public_metadata}, timeout=HTTP_TIMEOUT)
            if response.status_code != 200:
                raise RuntimeError("Clerk metadata write failed")
            written += 1
        except Exception as exc:
            failed += 1
            print(f"FAILED {change.email or change.user_id} ({type(exc).__name__})", file=sys.stderr)
    print(f"Written: {written}; failed: {failed}")
    return 1 if failed else (3 if blockers else 0)


def load_db_accounts(environment="cdr", app=None):
    """Read only user_id/role/is_active, including tombstones; never fall back to roles alone."""
    from auth.user_model import User

    app = app or users_app(environment)
    with app.app_context():
        return {row.user_id: LocalAccount(row.role, row.is_active)
                for row in User.query.with_entities(User.user_id, User.role, User.is_active).all()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--admins", required=True, help="verified primary admin emails, one per line")
    parser.add_argument("--apply", action="store_true", help="write to Clerk (default: dry run)")
    parser.add_argument("--grant-admin", action="append", default=[], metavar="EMAIL",
                        help="explicit admin repair; preview without --apply")
    parser.add_argument("--db-environment", choices=("cdr", "local", "cloud"), default="cdr")
    args = parser.parse_args(argv)
    import requests
    from configs.paths import CLERK_API_URL, CLERK_SECRET_KEY

    if not CLERK_API_URL or not CLERK_SECRET_KEY:
        print("CLERK_API_URL and CLERK_SECRET_KEY must be set.", file=sys.stderr)
        return 2
    try:
        admins = read_admins(args.admins)
        accounts = load_db_accounts(args.db_environment)
    except Exception as exc:
        print(f"FAILED local inventory ({type(exc).__name__})", file=sys.stderr)
        return 2
    return run(requests, CLERK_API_URL.rstrip("/"), CLERK_SECRET_KEY, accounts, admins,
               args.apply, grant_emails=args.grant_admin)


if __name__ == "__main__":
    sys.exit(main())
