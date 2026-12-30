"""Pydantic v2 schemas for module_jwt authentication and strict 3-role identity management."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from shared.auth import UserRole


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserPublic(BaseModel):
    user_id: str
    email: EmailStr
    full_name: str
    role: UserRole
    hostel_block: str | None = None
    assigned_scope: str | None = None
    roll_number: str | None = None
    room_number: str | None = None
    is_active: bool = True
    created_at: str


class StaffDirectoryEntry(BaseModel):
    user_id: str
    full_name: str
    email: EmailStr
    role: Literal["warden", "admin"]
    assigned_scope: str
    is_active: bool = True


class RegisterRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)
    role: str = Field(
        default="student",
        description="Client-supplied role; anything other than 'student' returns HTTP 403.",
    )
    hostel_block: Literal["Hostel-A", "Hostel-B", "Hostel-C"] = "Hostel-A"
    roll_number: str | None = Field(default=None, max_length=32)
    room_number: str | None = Field(default=None, max_length=24)


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(StrictModel):
    refresh_token: str = Field(min_length=10)


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UpdateMeRequest(StrictModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    room_number: str | None = Field(default=None, max_length=24)
    hostel_block: str | None = None
    role: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    refresh_expires_in: int
    user: UserPublic


class AdminProvisionWardenRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)
    hostel_block: Literal["Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess"] = "Hostel-A"


class AdminProvisionStaffRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)
    role: Literal["warden"] = "warden"
    assigned_scope: Literal["Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess"] = "Hostel-A"


class AdminUserActiveRequest(StrictModel):
    is_active: bool


class AdminUserHostelRequest(StrictModel):
    hostel_block: Literal["Hostel-A", "Hostel-B", "Hostel-C"]
    reason: str = Field(min_length=4, max_length=300)


class AllowlistEntry(BaseModel):
    email: EmailStr
    full_name: str = ""
    hostel_block: str | None = None
    roll_number: str | None = None
    active: bool = True
    added_at: str = ""


class AllowlistUpsertRequest(StrictModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=100)
    hostel_block: str = Field(default="Hostel-A", max_length=64)
    roll_number: str | None = Field(default=None, max_length=32)
    active: bool = True


class AuthHealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "module_jwt"
    storage_backend: Literal["mongodb", "sqlite_fallback"]
    allowlist_enforced: bool
    seeded_users: int
    admin_count: int = 1
    warden_count: int = 4
    operator_count: int = 0
