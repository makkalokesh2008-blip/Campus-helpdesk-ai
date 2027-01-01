"""Pydantic v2 schemas for module_jwt authentication and strict 3-role identity management."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from shared.auth import UserRole

KL_EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@kluniversity\.in$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z\s.'\-]{0,49}$")
ROLL_RE = re.compile(r"^[A-Z0-9]{6,15}$")


def validate_kl_email(value: str) -> str:
    cleaned = str(value).strip().lower()
    if not KL_EMAIL_RE.fullmatch(cleaned):
        raise ValueError("Please use your official @kluniversity.in email address.")
    return cleaned


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserPublic(BaseModel):
    user_id: str
    email: EmailStr
    first_name: str = ""
    last_name: str = ""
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
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    first_name: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=50)
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    role: str = Field(
        default="student",
        description="Client-supplied role; anything other than 'student' returns HTTP 403.",
    )
    hostel_block: Literal["Hostel-A", "Hostel-B", "Hostel-C"] = "Hostel-A"
    roll_number: str = Field(min_length=6, max_length=15)
    room_number: str | None = Field(default=None, max_length=24)

    @field_validator("email")
    @classmethod
    def _val_email(cls, v: str) -> str:
        return validate_kl_email(v)

    @field_validator("first_name", "last_name")
    @classmethod
    def _val_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = re.sub(r"\s+", " ", v.strip())
        if not s or not NAME_RE.fullmatch(s):
            raise ValueError("Names may contain letters, spaces, apostrophes, hyphens, or periods only.")
        return s

    @field_validator("roll_number")
    @classmethod
    def _val_roll(cls, v: str) -> str:
        s = v.strip().upper()
        if not ROLL_RE.fullmatch(s):
            raise ValueError("Roll number must be 6–15 alphanumeric characters (e.g., 2400030001).")
        return s


class LoginRequest(StrictModel):
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _val_email(cls, v: str) -> str:
        return validate_kl_email(v)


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
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)
    hostel_block: Literal["Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess"] = "Hostel-A"

    @field_validator("email")
    @classmethod
    def _val_email(cls, v: str) -> str:
        return validate_kl_email(v)


class AdminProvisionStaffRequest(StrictModel):
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)
    role: Literal["warden"] = "warden"
    assigned_scope: Literal["Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess"] = "Hostel-A"

    @field_validator("email")
    @classmethod
    def _val_email(cls, v: str) -> str:
        return validate_kl_email(v)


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
    email: str = Field(min_length=5, max_length=120)
    full_name: str = Field(min_length=2, max_length=100)
    hostel_block: str = Field(default="Hostel-A", max_length=64)
    roll_number: str | None = Field(default=None, max_length=32)
    active: bool = True

    @field_validator("email")
    @classmethod
    def _val_email(cls, v: str) -> str:
        return validate_kl_email(v)


class AuthHealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "module_jwt"
    storage_backend: Literal["mongodb", "sqlite_fallback"]
    allowlist_enforced: bool
    seeded_users: int
    admin_count: int = 1
    warden_count: int = 4
    operator_count: int = 0
