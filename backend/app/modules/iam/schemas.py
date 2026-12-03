"""IAM & RBAC & Modules 1-4 schemas."""
from datetime import date, datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, description="Email hoặc username")
    password: str = Field(..., min_length=4)


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)


class StudentQRLoginRequest(BaseModel):
    qr_token: str = Field(..., min_length=8)


class EnterKidModeRequest(BaseModel):
    student_id: uuid.UUID


class VerifyPinRequest(BaseModel):
    pin: str = Field(..., pattern=r"^\d{4,6}$")


class SetPinRequest(BaseModel):
    pin: str = Field(..., pattern=r"^\d{4,6}$")
    current_password: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int
    user: dict[str, Any]


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    permissions: list[str] = []


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    module_group: str
    description: str


class RolePermissionsUpdate(BaseModel):
    permission_codes: list[str]


class StudentCreate(BaseModel):
    student_code: str = Field(..., min_length=2, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=200)
    dob: date | None = None
    gender: str = "unknown"
    national_id: str | None = None
    boarding_enrolled: bool = True
    address: str | None = None
    notes: str | None = None
    class_id: uuid.UUID | None = None


class StudentUpdate(BaseModel):
    full_name: str | None = None
    dob: date | None = None
    gender: str | None = None
    status: str | None = None
    boarding_enrolled: bool | None = None
    address: str | None = None
    notes: str | None = None


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    student_code: str
    full_name: str
    dob: date | None
    gender: str
    status: str
    boarding_enrolled: bool
    qr_token_version: int
    address: str | None
    notes: str | None
    class_names: list[str] = []


class StaffCreate(BaseModel):
    staff_code: str = Field(..., min_length=2, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=200)
    staff_type: str = Field(default="teacher", pattern=r"^(teacher|staff)$")
    department: str = "to_chuyen_mon"
    subject_specialty: str | None = None
    department_group: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    username: str | None = None
    password: str | None = None
    role_code: str | None = None


class StaffUpdate(BaseModel):
    full_name: str | None = None
    department: str | None = None
    subject_specialty: str | None = None
    department_group: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    status: str | None = None


class StaffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID | None
    staff_code: str
    full_name: str
    staff_type: str
    department: str
    subject_specialty: str | None
    department_group: str | None
    phone: str | None
    email: str | None
    status: str


class ParentCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    phone: str | None = None
    email: EmailStr | None = None
    occupation: str | None = None
    username: str | None = None
    password: str | None = None
    kid_mode_pin: str | None = Field(default=None, pattern=r"^\d{4,6}$")


class ParentUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    occupation: str | None = None


class ParentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID | None
    full_name: str
    phone: str | None
    email: str | None
    occupation: str | None
    has_pin: bool = False
    children_names: list[str] = []


class ClaimInviteRequest(BaseModel):
    invite_code: str = Field(..., min_length=4, max_length=32)
    relationship_type: str = "parent"


class ParentalConsentUpdate(BaseModel):
    allow_camera_snapshot_storage: bool
    retention_days: int = Field(default=30, ge=7, le=90)


class ParentalConsentOut(BaseModel):
    student_id: uuid.UUID
    allow_camera_snapshot_storage: bool
    retention_days: int
    consented_at: datetime | None
    revoked_at: datetime | None


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: str | None
    before_data: dict[str, Any] | None
    after_data: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime
