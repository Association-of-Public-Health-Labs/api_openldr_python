import logging
import secrets
from functools import wraps

import requests
from flask_restful import Resource, reqparse
from auth.auth_service import (
    login_user_service,
    get_all_users_service,
    update_user_service,
    delete_user_service,
    create_user_service,
    provision_clerk_user_service,
    sync_clerk_user_service,
    logout_user_service,
    get_user_by_id_service,
    save_user_log_service,
    update_last_login_service,
)
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask import jsonify, request
from utilities.permissions import permissions_enforced
from configs.paths import *
from configs import paths as config_paths
from utilities.webhook_verification import (
    WebhookVerificationError,
    verify_svix_signature,
)

logger = logging.getLogger(__name__)


WEBHOOK_UNAUTHORIZED_BODY = {
    "status": 401,
    "error": "Unauthorized",
    "message": "Invalid webhook signature",
}
# from configs.paths_local import *

# With PERMISSIONS_ENFORCED on, users are managed in the admin dashboard (Clerk), not through the API.
RETIRED_ENDPOINTS = frozenset({"auth_users", "auth_create", "auth_update", "auth_delete"})
GONE_BODY = {
    "status": "error",
    "code": 410,
    "message": "Gone: user management is no longer available through this API",
}


class _RetirableResource(Resource):
    """Answers 410 on the retired /auth routes before any auth decorator runs (flag on only)."""

    def dispatch_request(self, *args, **kwargs):
        if permissions_enforced() and request.endpoint in RETIRED_ENDPOINTS:
            return GONE_BODY, 410
        return super().dispatch_request(*args, **kwargs)


# =============================================================================
# Helper Functions
# =============================================================================


def _error_response(status: int, error: str, message: str):
    """Create a standardized error response."""
    return jsonify({"status": status, "error": error, "message": message})


def _success_response(message: str, data: dict = None):
    """Create a standardized success response (never carries a token)."""
    response = {"status": 200, "message": message}
    if data is not None:
        response["data"] = data
    return jsonify(response)


def _user_service_error_response(result):
    """Map user-service errors to HTTP status without leaking server details."""
    if not isinstance(result, dict):
        return None
    status = result.get("code", result.get("status"))
    if isinstance(status, int) and 400 <= status <= 599:
        if status >= 500:
            result = {
                "status": status,
                "error": "Internal Server Error",
                "message": "An error occurred",
            }
        return result, status
    return None


def _active_account_required(method):
    """Recheck persisted account state after Flask-JWT validates the token."""
    @wraps(method)
    def wrapped(*args, **kwargs):
        try:
            user = get_user_by_id_service(get_jwt_identity())
        except Exception as exc:
            logger.error("Account validation failed (%s)", type(exc).__name__)
            return _user_service_error_response({"status": 500})
        if user is None:
            return _user_service_error_response({
                "status": 401, "error": "Unauthorized", "message": "User not authenticated",
            })
        return method(*args, **kwargs)
    return wrapped


def _get_clerk_headers():
    """Get headers for Clerk API requests."""
    return {
        "Authorization": f"Bearer {CLERK_SECRET_KEY}",
        "Content-Type": "application/json",
    }


def _fetch_clerk_user(user_id: str):
    """Fetch user details from Clerk API."""
    headers = _get_clerk_headers()
    response = requests.get(f"{CLERK_API_URL}/users/{user_id}", headers=headers)
    if response.status_code != 200:
        return None
    return response.json()


def _build_user_args_from_clerk(
    user_id: str, clerk_data: dict, role: str = "global"
) -> dict:
    """Build user arguments dictionary from Clerk API response."""
    email = clerk_data.get("email_addresses", [{}])[0].get("email_address")
    first_name = clerk_data.get("first_name")
    last_name = clerk_data.get("last_name")
    # Clerk authenticates through its signed tokens. A public Clerk identifier
    # must never double as a local password; Admin may set a local one later.
    local_password = secrets.token_urlsafe(48)

    return {
        "user_id": user_id,
        "first_name": first_name,
        "last_name": last_name,
        "username": f"{first_name}_{last_name}",
        "email": email,
        "provider": "clerk",
        "password": local_password,
        "confirm_password": local_password,
        "role": role,
    }


def _build_log_args(
    user_id: str,
    log_type: str,
    event: str,
    source: str,
    user_data: dict,
    extra: dict = None,
) -> dict:
    """Build log arguments dictionary."""
    log_details = {
        "event": event,
        "source": source,
        "user": user_data,
    }
    if extra:
        log_details.update(extra)

    return {
        "user_id": user_id,
        "log_type": log_type,
        "log_details": log_details,
    }


def _save_log_silent(log_args: dict):
    """Save log without blocking on failure."""
    try:
        save_user_log_service(log_args)
    except Exception:
        pass


# =============================================================================
# Controllers
# =============================================================================

class user_controller(_RetirableResource):
    """
    Class to handle user login, update, and deletion.
    """

    @jwt_required()
    @_active_account_required
    def get(self):
        """
        List active users in legacy mode; retired with PERMISSIONS_ENFORCED=1.
        ---
        tags:
            - Authentication
        security:
            - Bearer: []
        responses:
            200:
                description: Returns a list of active users in legacy mode.
            401:
                description: Unauthorized
            422:
                description: Malformed or unsupported local API JWT in legacy mode.
            410:
                description: Retired when PERMISSIONS_ENFORCED=1; manage users through Clerk.
            500:
                description: An Error Occurred
        """
        current_user = get_jwt_identity()

        if not current_user:
            return _user_service_error_response(
                {
                    "status": 401,
                    "error": "Unauthorized",
                    "message": "User not authenticated",
                }
            )

        try:
            result = get_all_users_service(current_user)
            error = _user_service_error_response(result)
            return error if error is not None else jsonify(result)
        except Exception as e:
            logger.error("User lookup failed (%s)", type(e).__name__)
            return _user_service_error_response({"status": 500})

    def post(self):
        """
        Handle POST request for user login.
        Requires username or email and password. Both identifiers, when supplied,
        must match the same unique local account. Clerk JWT authentication is independent.
        With PERMISSIONS_ENFORCED=1, only configured service usernames and secrets
        are accepted; human users authenticate through Clerk.
        ---
        tags:
            - Authentication
        security: []
        parameters:
            - $ref: '#/parameters/UserLoginParameters'
        responses:
            200:
                description: Returns a JWT token if login is successful.
            400:
                description: Invalid Parameters
            401:
                description: Invalid or ambiguous credentials
            500:
                description: An Error Occurred
        """
        parser = reqparse.RequestParser()
        parser.add_argument("username", type=lambda value: value, required=False)
        parser.add_argument("email", type=lambda value: value, required=False)
        parser.add_argument("password", type=lambda value: value, required=False)
        if request.is_json:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return _user_service_error_response({
                    "status": 400, "error": "Bad Request", "message": "A JSON object is required",
                })
            # reqparse flattens JSON lists before type validation. Keep the raw
            # values so the service can reject non-string credentials.
            args = {key: payload.get(key) for key in ("username", "email", "password")}
        else:
            args = parser.parse_args()

        try:
            result = login_user_service(args)
            error = _user_service_error_response(result)
            return error if error is not None else jsonify(result)
        except Exception as e:
            logger.error("Local login request failed (%s)", type(e).__name__)
            return _user_service_error_response({"status": 500})

    @jwt_required()
    @_active_account_required
    def put(self):
        """
        Handle PUT request for user update.
        Expects 'username', first_name', 'last_name', 'user_id', 'email', 'role', and optional 'password' and 'confirm_password' in the request body.
        ---
        tags:
            - Authentication
        security:
            - Bearer: []
        parameters:
            - $ref: '#/parameters/UserUpdateParameters'
        responses:
            200:
                description: Returns the updated user details.
            400:
                description: Invalid Parameters
            401:
                description: Unauthorized
            403:
                description: Forbidden
            422:
                description: Malformed or unsupported local API JWT in legacy mode.
            410:
                description: Retired when PERMISSIONS_ENFORCED=1; manage users through Clerk.
            500:
                description: An Error Occurred
        """
        current_user = get_jwt_identity()

        if not current_user:
            return _user_service_error_response(
                {
                    "status": 401,
                    "error": "Unauthorized",
                    "message": "User not authenticated",
                }
            )

        parser = reqparse.RequestParser()
        parser.add_argument("username", required=True)
        parser.add_argument("first_name", required=True)
        parser.add_argument("last_name", required=True)
        parser.add_argument("user_id", required=True)
        parser.add_argument("email", required=True)
        parser.add_argument("role", required=True)
        parser.add_argument("password", required=False, default=None)
        parser.add_argument("confirm_password", required=False, default=None)
        args = parser.parse_args()

        try:
            result = update_user_service(args, current_user)
            error = _user_service_error_response(result)
            return error if error is not None else jsonify(result)
        except Exception as e:
            logger.error("User update failed (%s)", type(e).__name__)
            return _user_service_error_response({"status": 500})

    @jwt_required()
    @_active_account_required
    def delete(self):
        """
        Logically deactivate a user, preserving the row and audit history.
        Requires an active Admin and 'user_id' in the request body. Repeating
        the operation returns the same success shape without changing updated_at
        or recording another transition. Existing tokens are refused on the next request.
        ---
        tags:
            - Authentication
        security:
            - Bearer: []
        parameters:
            - $ref: '#/parameters/UserDeletionParameters'
        responses:
            200:
                description: User deactivated or already inactive. The existing success payload is preserved.
            400:
                description: Invalid Parameters
            401:
                description: Unauthorized
            403:
                description: Forbidden
            404:
                description: Target user does not exist.
            422:
                description: Malformed or unsupported local API JWT in legacy mode.
            410:
                description: Retired when PERMISSIONS_ENFORCED=1; Clerk deletion events deactivate accounts.
            500:
                description: An Error Occurred
        """
        current_user = get_jwt_identity()

        if not current_user:
            return _user_service_error_response(
                {
                    "status": 401,
                    "error": "Unauthorized",
                    "message": "User not authenticated",
                }
            )

        parser = reqparse.RequestParser()
        parser.add_argument("user_id", required=True)
        args = parser.parse_args()

        try:
            result = delete_user_service(args.user_id, current_user)
            error = _user_service_error_response(result)
            return error if error is not None else jsonify(result)
        except Exception as e:
            logger.error("User deletion failed (%s)", type(e).__name__)
            return _user_service_error_response({"status": 500})


class user_create_controller(_RetirableResource):
    @jwt_required()
    @_active_account_required
    def post(self):
        """
        Create a user on behalf of a persisted Admin.
        The caller's stored role must be exactly Admin; JWT role claims do not grant access.
        Supported roles are Admin, global, vl, dpi, tb_gx, tb_cl, ad and unassigned user. Clerk provisioning uses a separate signed webhook.
        ---
        tags:
            - Authentication
        parameters:
            - $ref: '#/parameters/UserCreateParameters'
        responses:
            200:
                description: Returns a success message if user is created successfully.
            400:
                description: Invalid Parameters
            401:
                description: Missing or expired API JWT
            403:
                description: Caller has no local account with the Admin role
            422:
                description: Malformed API JWT
            410:
                description: Retired when PERMISSIONS_ENFORCED=1; manage users through Clerk.
            500:
                description: An Error Occurred
        """
        current_user = get_jwt_identity()

        if not current_user:
            return _user_service_error_response(
                {
                    "status": 401,
                    "error": "Unauthorized",
                    "message": "User not authenticated",
                }
            )

        parser = reqparse.RequestParser()
        parser.add_argument("username", required=True)
        parser.add_argument("first_name", required=True)
        parser.add_argument("last_name", required=True)
        parser.add_argument("password", required=True)
        parser.add_argument("confirm_password", required=True)
        parser.add_argument("email", required=True)
        parser.add_argument("role", required=True)
        args = parser.parse_args()

        try:
            result = create_user_service(args, current_user)
            error = _user_service_error_response(result)
            if error is not None:
                return error
            return jsonify(result)
        except Exception as e:
            logger.error("User creation failed (%s)", type(e).__name__)
            return _user_service_error_response({"status": 500})


class clerk_user_controller(Resource):
    """
    Controller to handle Clerk webhook events for user authentication.

    Every request must carry a valid Svix signature made with
    ``CLERK_WEBHOOK_SECRET_KEY``; anything else gets a fixed 401 before the
    payload is parsed. Responses never include an access token: Clerk is the
    caller and ignores the body. API tokens come only from ``/auth/login``.
    """

    # Event handler mapping
    EVENT_HANDLERS = {
        "session.removed": "_handle_session_end",
        "session.ended": "_handle_session_end",
        "session.created": "_handle_session_created",
        "user.created": "_handle_user_created",
        "user.updated": "_handle_user_updated",
        "user.deleted": "_handle_user_deleted",
    }

    def post(self):
        """
        Handle POST request from clerk user authentication webhook.
        ---
        tags:
            - Clerk/Webhook
        security: []
        parameters:
            - name: svix-id
              in: header
              required: true
              type: string
              description: Signed webhook message identifier.
            - name: svix-timestamp
              in: header
              required: true
              type: string
              description: Signed Unix timestamp; checked for freshness.
            - name: svix-signature
              in: header
              required: true
              type: string
              description: Svix signature verified against the configured webhook secret.
        responses:
            200:
                description: Returns a success message webhook is received.
            400:
                description: Invalid Parameters
            401:
                description: Missing or invalid Svix signature
            403:
                description: Forbidden
            500:
                description: An Error Occurred
        """
        try:
            verify_svix_signature(
                request.headers,
                request.get_data(),
                config_paths.CLERK_WEBHOOK_SECRET_KEY,
            )
        except WebhookVerificationError as exc:
            logger.warning("Rejected Clerk webhook: %r", exc)
            return WEBHOOK_UNAUTHORIZED_BODY, 401

        data = request.get_json(silent=True)

        if not data:
            return _error_response(400, "Bad Request", "Invalid payload")

        try:
            event_type = data.get("type")
            handler_name = self.EVENT_HANDLERS.get(event_type)

            if handler_name:
                handler = getattr(self, handler_name)
                return handler(data)

            return _error_response(
                400, "Bad Request", f"Unknown event type: {event_type}"
            )

        except Exception as e:
            return _error_response(500, "Internal Server Error", str(e))

    def _handle_session_end(self, data: dict):
        """Handle session.removed and session.ended events."""
        user_id = data.get("data", {}).get("user_id")
        status = data.get("data", {}).get("status")

        clerk_data = _fetch_clerk_user(user_id)
        if not clerk_data:
            return _error_response(
                400, "Bad Request", "Failed to fetch user from Clerk API"
            )

        args = _build_user_args_from_clerk(user_id, clerk_data)
        logout = logout_user_service(args)

        log_type = "logout" if status == "removed" else "session_ended"
        event = "user_logout"
        user_data = {
            "user_id": user_id,
            "first_name": clerk_data.get("first_name"),
            "last_name": clerk_data.get("last_name"),
            "email": clerk_data.get("email_addresses", [{}])[0].get("email_address"),
        }
        log_args = _build_log_args(
            user_id, log_type, event, "auth_controller.clerk_webhook", user_data
        )
        _save_log_silent(log_args)

        return _success_response(logout.get("message"), logout.get("data"))

    def _handle_session_created(self, data: dict):
        """Handle session.created event - login existing user or create new user."""
        user_id = data.get("data", {}).get("user_id")

        if not user_id:
            return _error_response(
                400, "Bad Request", "User ID not found in session data"
            )

        clerk_data = _fetch_clerk_user(user_id)
        if not clerk_data:
            return _error_response(
                400, "Bad Request", "Failed to fetch user details from Clerk API"
            )

        # A deactivated row is a tombstone, not a missing Clerk account.
        existing_user = get_user_by_id_service(user_id, include_inactive=True)

        if existing_user:
            return self._login_existing_user(existing_user, data)
        else:
            return self._create_new_user_from_clerk(user_id, clerk_data)

    def _login_existing_user(self, user, data: dict):
        """Record a Clerk login for an existing user (no token is issued)."""
        if not user.is_active:
            return _user_service_error_response({
                "status": 401, "error": "Unauthorized", "message": "Invalid credentials",
            })
        error = _user_service_error_response(update_last_login_service(user.user_id))
        if error is not None:
            return error

        user_data = {
            "user_id": user.user_id,
            "user_name": user.user_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "role": user.role,
        }
        extra = {
            "message": "User logged in via Clerk session.created",
            "context": {
                "user_agent": request.headers.get("User-Agent"),
                "ip": request.headers.get("X-Forwarded-For", request.remote_addr),
                "clerk_session_id": data.get("data", {}).get("id"),
            },
        }
        log_args = _build_log_args(
            user.user_id,
            "login",
            "login",
            "auth_controller.clerk_user_controller.session_created",
            user_data,
            extra,
        )
        _save_log_silent(log_args)

        return _success_response(
            "User session created successfully",
            {
                "user_id": user.user_id,
                "user_name": user.user_name,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email_address": user.email,
                "role": user.role,
            },
        )

    def _create_new_user_from_clerk(self, user_id: str, clerk_data: dict):
        """Provision a new user (role ``global``) after the webhook signature is verified."""
        args = _build_user_args_from_clerk(user_id, clerk_data)
        try:
            user_create = provision_clerk_user_service(args)
        except Exception as exc:
            logger.error("Clerk user provisioning failed (%s)", type(exc).__name__)
            return _user_service_error_response({"status": 500})
        error = _user_service_error_response(user_create)
        if error is not None:
            return error

        user_data = {
            "user_id": user_id,
            "first_name": clerk_data.get("first_name"),
            "last_name": clerk_data.get("last_name"),
            "email": clerk_data.get("email_addresses", [{}])[0].get("email_address"),
        }
        log_args = _build_log_args(
            user_id,
            "user_created",
            "user_created",
            "auth_controller.clerk_webhook",
            user_data,
        )
        _save_log_silent(log_args)

        return _success_response(user_create.get("message"), user_create.get("data"))

    def _handle_user_created(self, data: dict):
        """Handle user.created event."""
        user_id = data.get("data", {}).get("id")

        clerk_data = _fetch_clerk_user(user_id)
        if not clerk_data:
            return _error_response(
                400, "Bad Request", "Failed to fetch user from Clerk API"
            )

        return self._create_new_user_from_clerk(user_id, clerk_data)

    def _handle_user_updated(self, data: dict):
        """Handle user.updated event."""
        user_id = data.get("data", {}).get("id")

        clerk_data = _fetch_clerk_user(user_id)
        if not clerk_data:
            return _error_response(
                400, "Bad Request", "Failed to fetch user from Clerk API"
            )

        args = _build_user_args_from_clerk(user_id, clerk_data)
        try:
            user_update = sync_clerk_user_service(args)
        except Exception as exc:
            logger.error("Clerk profile update failed (%s)", type(exc).__name__)
            return _user_service_error_response({"status": 500})
        error = _user_service_error_response(user_update)
        if error is not None:
            return error

        user_data = {
            "user_id": user_id,
            "first_name": clerk_data.get("first_name"),
            "last_name": clerk_data.get("last_name"),
            "email": clerk_data.get("email_addresses", [{}])[0].get("email_address"),
        }
        log_args = _build_log_args(
            user_id,
            "user_updated",
            "user_updated",
            "auth_controller.clerk_webhook",
            user_data,
        )
        _save_log_silent(log_args)

        return _success_response(user_update.get("message"), user_update.get("data"))

    def _handle_user_deleted(self, data: dict):
        """Deactivate after Svix verification; audit only the atomic transition."""
        user_id = data.get("data", {}).get("id")

        deleted = delete_user_service(user_id)

        error = _user_service_error_response(deleted)
        if error is not None:
            return error
        return _success_response(deleted.get("message"), deleted.get("data"))
