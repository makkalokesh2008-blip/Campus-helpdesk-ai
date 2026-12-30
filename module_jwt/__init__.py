"""Module JWT: Shared authentication, Argon2id/bcrypt hashing, RBAC, and Auth microservice."""

from module_jwt.security import (
    AuthenticatedUser,
    RoleType,
    UserRole,
    create_access_token,
    create_refresh_token,
    ensure_ticket_access,
    get_cors_origins,
    get_current_user,
    hash_password,
    load_root_env,
    register_json_error_handlers,
    require_roles,
    verify_password,
    verify_token,
)

__all__ = [
    "AuthenticatedUser",
    "RoleType",
    "UserRole",
    "create_access_token",
    "create_refresh_token",
    "ensure_ticket_access",
    "get_cors_origins",
    "get_current_user",
    "hash_password",
    "load_root_env",
    "register_json_error_handlers",
    "require_roles",
    "verify_password",
    "verify_token",
]
