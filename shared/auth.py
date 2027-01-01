"""ONE canonical shared JWT verification, Argon2id hashing, 3-role RBAC & JSON error dependency.

Imported identically by module_jwt, module_1, module_2, module_3, and module_4.
Strictly enforces the Problem Statement #33 3-role model: student, warden, admin.
"""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher
from pydantic import BaseModel

from shared.config import get_cors_origins, load_root_env

load_root_env()

UserRole = Literal["student", "warden", "admin"]
RoleType = UserRole
TokenKind = Literal["access", "refresh"]
HostelBlock = Literal["Hostel-A", "Hostel-B", "Hostel-C"]
TicketScope = Literal["Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess", "Campus-Common"]

VALID_ROLES: tuple[str, ...] = ("student", "warden", "admin")
VALID_HOSTEL_BLOCKS: tuple[str, ...] = ("Hostel-A", "Hostel-B", "Hostel-C")
VALID_SCOPES: tuple[str, ...] = (
    "Hostel-A",
    "Hostel-B",
    "Hostel-C",
    "Central-Mess",
    "Campus-Common",
)

logger = logging.getLogger("campus_helpdesk.auth")


@dataclass(frozen=True)
class AuthConfig:
    secret_key: str
    algorithm: str
    access_expire_minutes: int
    refresh_expire_days: int
    issuer: str
    audience: str


def get_auth_config() -> AuthConfig:
    """Read JWT settings dynamically from environment variables."""
    load_root_env()
    return AuthConfig(
        secret_key=os.getenv(
            "JWT_SECRET_KEY",
            "dev-campus-helpdesk-change-me-in-production-32bytes-min",
        ),
        algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        access_expire_minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "15")),
        refresh_expire_days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "7")),
        issuer=os.getenv("JWT_ISSUER", "campus-helpdesk-auth"),
        audience=os.getenv("JWT_AUDIENCE", "campus-helpdesk-services"),
    )


password_hasher = PasswordHash((Argon2Hasher(), BcryptHasher()))


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id (never reversible encryption)."""
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored Argon2id/bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return password_hasher.verify(plain_password, hashed_password)
    except Exception:
        return False


class AuthenticatedUser(BaseModel):
    """Claims extracted from a verified JWT access or refresh token."""

    user_id: str
    email: str
    full_name: str
    role: UserRole
    hostel_block: str | None = None
    assigned_scope: str | None = None
    token_type: TokenKind = "access"
    jti: str = ""
    exp: int = 0


def _build_token_payload(
    *,
    user_id: str,
    email: str,
    full_name: str,
    role: UserRole,
    hostel_block: str | None,
    assigned_scope: str | None,
    token_type: TokenKind,
    expires_delta: timedelta,
    cfg: AuthConfig,
) -> tuple[dict[str, Any], int, int]:
    now = datetime.now(timezone.utc)
    expire_at = now + expires_delta
    exp_ts = int(expire_at.timestamp())
    scope = assigned_scope or hostel_block
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "full_name": full_name,
        "role": role,
        "hostel_block": hostel_block,
        "assigned_scope": scope,
        "type": token_type,
        "iss": cfg.issuer,
        "aud": cfg.audience,
        "iat": int(now.timestamp()),
        "exp": exp_ts,
        "jti": str(uuid.uuid4()),
    }
    return payload, int(expires_delta.total_seconds()), exp_ts


def create_access_token(
    *,
    user_id: str,
    email: str,
    full_name: str,
    role: UserRole,
    hostel_block: str | None = None,
    assigned_scope: str | None = None,
) -> tuple[str, int]:
    """Issue a short-lived signed JWT access token and return (token, expires_in_seconds)."""
    cfg = get_auth_config()
    payload, ttl_seconds, _ = _build_token_payload(
        user_id=user_id,
        email=email,
        full_name=full_name,
        role=role,
        hostel_block=hostel_block,
        assigned_scope=assigned_scope,
        token_type="access",
        expires_delta=timedelta(minutes=cfg.access_expire_minutes),
        cfg=cfg,
    )
    token = jwt.encode(payload, cfg.secret_key, algorithm=cfg.algorithm)
    return token, ttl_seconds


def create_refresh_token(
    *,
    user_id: str,
    email: str,
    full_name: str,
    role: UserRole,
    hostel_block: str | None = None,
    assigned_scope: str | None = None,
) -> tuple[str, int, str, int]:
    """Issue a signed JWT refresh token and return (token, expires_in_seconds, jti, exp_ts)."""
    cfg = get_auth_config()
    payload, ttl_seconds, exp_ts = _build_token_payload(
        user_id=user_id,
        email=email,
        full_name=full_name,
        role=role,
        hostel_block=hostel_block,
        assigned_scope=assigned_scope,
        token_type="refresh",
        expires_delta=timedelta(days=cfg.refresh_expire_days),
        cfg=cfg,
    )
    token = jwt.encode(payload, cfg.secret_key, algorithm=cfg.algorithm)
    return token, ttl_seconds, str(payload["jti"]), exp_ts


def verify_token(token: str, *, expected_type: TokenKind = "access") -> AuthenticatedUser:
    """Decode and strictly verify a JWT access or refresh token (strictly 3 roles)."""
    cfg = get_auth_config()
    try:
        claims = jwt.decode(
            token,
            cfg.secret_key,
            algorithms=[cfg.algorithm],
            issuer=cfg.issuer,
            audience=cfg.audience,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "type", "role", "jti"]},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    token_type = claims.get("type")
    if token_type != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Expected '{expected_type}' token, received '{token_type}'",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role = claims.get("role")
    if role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token contains an unrecognized or retired role claim",
            headers={"WWW-Authenticate": "Bearer"},
        )

    hostel_block = claims.get("hostel_block")
    assigned_scope = claims.get("assigned_scope") or hostel_block

    return AuthenticatedUser(
        user_id=str(claims["sub"]),
        email=str(claims.get("email", "")),
        full_name=str(claims.get("full_name", "")),
        role=role,
        hostel_block=hostel_block,
        assigned_scope=assigned_scope,
        token_type=expected_type,
        jti=str(claims.get("jti", "")),
        exp=int(claims.get("exp", 0)),
    )


_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedUser:
    """FastAPI dependency enforcing a valid Bearer JWT access token and active account."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization Bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = verify_token(credentials.credentials, expected_type="access")

    try:
        from module_jwt.db import get_user_by_id

        record = get_user_by_id(user.user_id)
        if record is not None and not bool(record.get("is_active", True)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account has been deactivated by an administrator",
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.debug("Skipping active-flag lookup during stateless token check: %s", exc)

    return user


def require_roles(*allowed_roles: UserRole):
    """FastAPI dependency factory enforcing strict 3-role RBAC (HTTP 403 on mismatch)."""
    allowed: Iterable[UserRole] = tuple(allowed_roles)

    async def _role_guard(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{current_user.role}' is not authorized for this operation. "
                    f"Required: {', '.join(allowed)}"
                ),
            )
        return current_user

    return _role_guard


def ensure_ticket_access(
    user: AuthenticatedUser,
    *,
    owner_id: str,
    assigned_warden: str | None = None,
    ticket_hostel_block: str | None = None,
    ticket_scope: str | None = None,
    ticket_category: str | None = None,
    ticket_status: str | None = None,
) -> None:
    """Enforce strict multi-tenant & exclusive block/domain isolation across student, warden, admin."""
    if user.role == "admin":
        return

    resolved_scope = ticket_scope or ticket_hostel_block or "Hostel-A"
    user_scope = user.assigned_scope or user.hostel_block

    if user.role == "warden":
        if user_scope == "Central-Mess":
            if resolved_scope == "Central-Mess" or ticket_category == "mess_food":
                return
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Central Mess Warden can only access Central-Mess / food hygiene tickets",
            )

        # Hostel-A / Hostel-B / Hostel-C wardens NEVER see Central-Mess or other hostels or Campus-Common
        if user_scope and resolved_scope == user_scope and ticket_category != "mess_food":
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Warden for '{user_scope}' cannot access tickets scoped to '{resolved_scope}'",
        )

    if user.role == "student" and owner_id == user.user_id:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access another student's complaint ticket",
    )


def _error_body(code: str, message: str, status_code: int, details: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "status": status_code,
        }
    }
    if details is not None:
        body["error"]["details"] = details
    return body


def register_json_error_handlers(app: FastAPI) -> None:
    """Install consistent JSON-only error handlers (never HTML) for 401, 403, 404, 409, 413, 415, 422, 500."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
            422: "UNPROCESSABLE_ENTITY",
        }
        if isinstance(exc.detail, dict) and "code" in exc.detail and "message" in exc.detail:
            extra = {
                k: v
                for k, v in exc.detail.items()
                if k not in ("code", "message", "details")
            }
            merged_details = exc.detail.get("details")
            if extra:
                if isinstance(merged_details, dict):
                    merged_details = {**extra, **merged_details}
                elif merged_details is None:
                    merged_details = extra
            return JSONResponse(
                status_code=exc.status_code,
                content=_error_body(
                    str(exc.detail["code"]),
                    str(exc.detail["message"]),
                    exc.status_code,
                    merged_details,
                ),
                headers=exc.headers,
            )
        code = code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        details = None if isinstance(exc.detail, str) else exc.detail
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(code, message, exc.status_code, details),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = jsonable_encoder(
            exc.errors(),
            custom_encoder={Exception: lambda e: str(e)},
        )
        # Prefer the first clear custom validator message over generic wrapper copy
        msg = "Request schema validation failed"
        if safe_errors and isinstance(safe_errors[0], dict) and safe_errors[0].get("msg"):
            raw_msg = str(safe_errors[0]["msg"])
            msg = raw_msg.removeprefix("Value error, ").strip() or msg
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_body(
                "VALIDATION_ERROR",
                msg,
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                safe_errors,
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                "INTERNAL_SERVER_ERROR",
                "An unexpected internal error occurred",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            ),
        )


__all__ = [
    "AuthConfig",
    "AuthenticatedUser",
    "HostelBlock",
    "RoleType",
    "TicketScope",
    "TokenKind",
    "UserRole",
    "VALID_HOSTEL_BLOCKS",
    "VALID_ROLES",
    "VALID_SCOPES",
    "create_access_token",
    "create_refresh_token",
    "ensure_ticket_access",
    "get_auth_config",
    "get_cors_origins",
    "get_current_user",
    "hash_password",
    "load_root_env",
    "password_hasher",
    "register_json_error_handlers",
    "require_roles",
    "verify_password",
    "verify_token",
]
