"""FastAPI Auth Microservice (module_jwt, port 8000) — Strict 3-Role RBAC."""

from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from module_jwt.db import (
    create_user,
    get_user_by_email,
    get_user_by_id,
    get_user_by_roll_number,
    init_auth_db,
    is_allowlist_enforced,
    is_email_allowlisted,
    list_all_users,
    list_allowlist,
    remove_allowlist_entry,
    revoke_refresh_token,
    rotate_refresh_token,
    set_user_active,
    store_refresh_token,
    update_user_hostel_block,
    update_user_password,
    update_user_profile,
    upsert_allowlist_entry,
)
from module_jwt.schemas import (
    AdminProvisionWardenRequest,
    AdminUserActiveRequest,
    AdminUserHostelRequest,
    AllowlistEntry,
    AllowlistUpsertRequest,
    AuthHealthResponse,
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    StaffDirectoryEntry,
    TokenResponse,
    UpdateMeRequest,
    UserPublic,
)
from shared.auth import (
    AuthenticatedUser,
    create_access_token,
    create_refresh_token,
    get_cors_origins,
    get_current_user,
    register_json_error_handlers,
    require_roles,
    verify_password,
    verify_token,
)


def _to_public(user_doc: dict) -> UserPublic:
    return UserPublic(
        user_id=user_doc["user_id"],
        email=user_doc["email"],
        first_name=user_doc.get("first_name") or "",
        last_name=user_doc.get("last_name") or "",
        full_name=user_doc["full_name"],
        role=user_doc["role"],
        hostel_block=user_doc.get("hostel_block"),
        assigned_scope=user_doc.get("assigned_scope") or user_doc.get("hostel_block"),
        roll_number=user_doc.get("roll_number"),
        room_number=user_doc.get("room_number"),
        is_active=bool(user_doc.get("is_active", True)),
        created_at=user_doc["created_at"],
    )


def _issue_session_tokens(
    user_doc: dict, *, store_new_refresh: bool = True
) -> tuple[TokenResponse, str, int]:
    scope = user_doc.get("assigned_scope") or user_doc.get("hostel_block")
    access_token, expires_in = create_access_token(
        user_id=user_doc["user_id"],
        email=user_doc["email"],
        full_name=user_doc["full_name"],
        role=user_doc["role"],
        hostel_block=user_doc.get("hostel_block"),
        assigned_scope=scope,
    )
    refresh_token, refresh_expires_in, refresh_jti, refresh_exp = create_refresh_token(
        user_id=user_doc["user_id"],
        email=user_doc["email"],
        full_name=user_doc["full_name"],
        role=user_doc["role"],
        hostel_block=user_doc.get("hostel_block"),
        assigned_scope=scope,
    )
    if store_new_refresh:
        store_refresh_token(refresh_jti, user_doc["user_id"], refresh_exp)
    resp = TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        refresh_expires_in=refresh_expires_in,
        user=_to_public(user_doc),
    )
    return resp, refresh_jti, refresh_exp


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_auth_db()
    yield


app = FastAPI(
    title="Campus Helpdesk Auth Service (module_jwt)",
    version="3.0.0",
    description="Argon2id + HS256 JWT authentication, refresh rotation/revocation, and strict 3-role RBAC (student, warden, admin).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_origin_regex=r"^https://[a-z0-9\-]+\.trycloudflare\.com$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Storage-Backend", "X-Provider-Mode"],
)

register_json_error_handlers(app)


@app.get("/health", response_model=AuthHealthResponse, tags=["health"])
@app.get("/auth/health", response_model=AuthHealthResponse, tags=["health"])
async def health(response: Response) -> AuthHealthResponse:
    backend, count = init_auth_db()
    users = list_all_users()
    admins = sum(1 for u in users if u["role"] == "admin")
    wardens = sum(1 for u in users if u["role"] == "warden")
    response.headers["X-Storage-Backend"] = backend
    return AuthHealthResponse(
        status="ok",
        service="module_jwt",
        storage_backend=backend,
        allowlist_enforced=is_allowlist_enforced(),
        seeded_users=count,
        admin_count=admins,
        warden_count=wardens,
        operator_count=0,
    )


@app.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["auth"],
)
async def register(payload: RegisterRequest, response: Response) -> TokenResponse:
    backend, _ = init_auth_db()
    response.headers["X-Storage-Backend"] = backend

    if payload.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration is strictly restricted to students; role escalation is forbidden",
        )

    if is_allowlist_enforced() and not is_email_allowlisted(payload.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email is not on the approved student allowlist",
        )

    if get_user_by_email(payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this @kluniversity.in email already exists.",
        )

    if get_user_by_roll_number(payload.roll_number) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this roll number is already registered.",
        )

    first = (payload.first_name or "").strip()
    last = (payload.last_name or "").strip()
    if not first and payload.full_name:
        parts = payload.full_name.strip().split()
        first = parts[0]
        last = " ".join(parts[1:]) if len(parts) > 1 else ""
    if not first:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="First name is required.",
        )
    full_name = f"{first} {last}".strip()

    user_doc = create_user(
        email=payload.email,
        first_name=first,
        last_name=last,
        full_name=full_name,
        role="student",
        hostel_block=payload.hostel_block,
        assigned_scope=payload.hostel_block,
        roll_number=payload.roll_number,
        room_number=payload.room_number,
        password=payload.password,
    )
    tokens, _, _ = _issue_session_tokens(user_doc)
    return tokens


@app.post("/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(payload: LoginRequest, response: Response) -> TokenResponse:
    backend, _ = init_auth_db()
    response.headers["X-Storage-Backend"] = backend

    user_doc = get_user_by_email(payload.email)
    if user_doc is None or not verify_password(payload.password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not bool(user_doc.get("is_active", True)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has been deactivated by an administrator",
        )
    tokens, _, _ = _issue_session_tokens(user_doc)
    return tokens


@app.post("/auth/refresh", response_model=TokenResponse, tags=["auth"])
async def refresh(payload: RefreshRequest, response: Response) -> TokenResponse:
    backend, _ = init_auth_db()
    response.headers["X-Storage-Backend"] = backend

    claims = verify_token(payload.refresh_token, expected_type="refresh")
    user_doc = get_user_by_id(claims.user_id)
    if user_doc is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User associated with refresh token no longer exists",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not bool(user_doc.get("is_active", True)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has been deactivated",
        )

    tokens, new_jti, new_exp = _issue_session_tokens(user_doc, store_new_refresh=False)
    rotated = rotate_refresh_token(claims.jti, new_jti, user_doc["user_id"], new_exp)
    if not rotated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked or already rotated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return tokens


@app.post("/auth/logout", status_code=status.HTTP_200_OK, tags=["auth"])
async def logout(payload: LogoutRequest) -> dict[str, str]:
    claims = verify_token(payload.refresh_token, expected_type="refresh")
    revoke_refresh_token(claims.jti)
    return {"status": "revoked"}


@app.get("/auth/me", response_model=UserPublic, tags=["auth"])
async def me(current_user: AuthenticatedUser = Depends(get_current_user)) -> UserPublic:
    init_auth_db()
    user_doc = get_user_by_id(current_user.user_id)
    if user_doc is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user record not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _to_public(user_doc)


@app.patch("/auth/me", response_model=UserPublic, tags=["auth"])
@app.patch("/users/me", response_model=UserPublic, tags=["auth"])
async def update_me(
    payload: UpdateMeRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserPublic:
    """Students may update display name/room only; changing hostel_block or role is HTTP 403."""
    if payload.role is not None and payload.role != current_user.role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "role_change_forbidden", "message": "Users cannot modify their own role."},
        )
    if payload.hostel_block is not None and payload.hostel_block != current_user.hostel_block:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "hostel_change_forbidden",
                "message": "Only an Administrator can transfer your registered hostel block.",
            },
        )
    updated = update_user_profile(
        current_user.user_id,
        full_name=payload.full_name,
        room_number=payload.room_number,
    )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return _to_public(updated)


@app.post("/auth/change-password", tags=["auth"])
async def change_password(
    payload: ChangePasswordRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, str]:
    user_doc = get_user_by_id(current_user.user_id)
    if user_doc is None or not verify_password(payload.current_password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect",
        )
    update_user_password(current_user.user_id, payload.new_password)
    return {"status": "password_updated"}


@app.get("/auth/staff-directory", response_model=list[StaffDirectoryEntry], tags=["auth"])
async def staff_directory(
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[StaffDirectoryEntry]:
    """Authenticated non-secret directory of the 4 scoped wardens and Campus-Common Admin."""
    users = list_all_users()
    return [
        StaffDirectoryEntry(
            user_id=u["user_id"],
            full_name=u["full_name"],
            email=u["email"],
            role=u["role"],
            assigned_scope=u.get("assigned_scope") or u.get("hostel_block") or "Campus-Common",
            is_active=bool(u.get("is_active", True)),
        )
        for u in users
        if u["role"] in ("warden", "admin")
    ]


# ---------------------------------------------------------------------------
# Admin-Only User, Warden Provisioning, Hostel Transfer & Allowlist Controls
# ---------------------------------------------------------------------------
@app.get("/auth/admin/users", response_model=list[UserPublic], tags=["admin"])
async def admin_list_users(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[UserPublic]:
    return [_to_public(u) for u in list_all_users()]


@app.post(
    "/auth/admin/wardens",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["admin"],
)
async def admin_provision_warden(
    payload: AdminProvisionWardenRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> UserPublic:
    if get_user_by_email(payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )
    created = create_user(
        email=payload.email,
        full_name=payload.full_name,
        role="warden",
        hostel_block=payload.hostel_block,
        assigned_scope=payload.hostel_block,
        password=payload.password,
    )
    return _to_public(created)


@app.patch("/auth/admin/users/{user_id}/active", response_model=UserPublic, tags=["admin"])
async def admin_set_user_active(
    user_id: str,
    payload: AdminUserActiveRequest,
    admin_user: AuthenticatedUser = Depends(require_roles("admin")),
) -> UserPublic:
    if user_id == admin_user.user_id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active session account",
        )
    updated = set_user_active(user_id, payload.is_active)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return _to_public(updated)


@app.patch("/auth/admin/users/{user_id}/hostel", response_model=UserPublic, tags=["admin"])
async def admin_transfer_student_hostel(
    user_id: str,
    payload: AdminUserHostelRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> UserPublic:
    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target["role"] != "student":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hostel block transfer applies to student accounts only",
        )
    updated = update_user_hostel_block(user_id, payload.hostel_block)
    return _to_public(updated)  # type: ignore[arg-type]


@app.get("/auth/admin/allowlist", response_model=list[AllowlistEntry], tags=["admin"])
async def admin_get_allowlist(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[AllowlistEntry]:
    return [AllowlistEntry(**entry) for entry in list_allowlist()]


@app.post("/auth/admin/allowlist", response_model=AllowlistEntry, tags=["admin"])
async def admin_upsert_allowlist(
    payload: AllowlistUpsertRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> AllowlistEntry:
    saved = upsert_allowlist_entry(
        email=payload.email,
        full_name=payload.full_name,
        hostel_block=payload.hostel_block,
        roll_number=payload.roll_number,
        active=payload.active,
    )
    return AllowlistEntry(**saved)


@app.delete("/auth/admin/allowlist/{email}", tags=["admin"])
async def admin_delete_allowlist(
    email: str,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict[str, bool]:
    deleted = remove_allowlist_entry(email)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not in allowlist")
    return {"deleted": True}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "module_jwt.main:app",
        host=os.getenv("AUTH_SERVICE_HOST", "0.0.0.0"),
        port=int(os.getenv("AUTH_SERVICE_PORT", "8000")),
        reload=True,
    )
