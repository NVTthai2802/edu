"""Module 5: AcademicYear, Classes, Enrollments & Teacher Assignments schemas."""
from datetime import date, datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field


class AcademicYearCreate(BaseModel):
    name: str = Field(..., min_length=4, max_length=64)
    start_date: date
    end_date: date
    is_current: bool = False


class AcademicYearOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    is_current: bool


class SchoolClassCreate(BaseModel):
    academic_year_id: uuid.UUID
    grade_level: int = Field(..., ge=1, le=5)
    name: str = Field(..., min_length=2, max_length=64)
    class_type: str = Field(default="homeroom", pattern=r"^(homeroom|club|moving)$")
    homeroom_teacher_id: uuid.UUID | None = None
    room_name: str | None = None
    capacity: int = Field(default=40, ge=5, le=100)


class SchoolClassUpdate(BaseModel):
    grade_level: int | None = Field(default=None, ge=1, le=5)
    name: str | None = None
    class_type: str | None = Field(default=None, pattern=r"^(homeroom|club|moving)$")
    homeroom_teacher_id: uuid.UUID | None = None
    room_name: str | None = None
    capacity: int | None = Field(default=None, ge=5, le=100)


class SchoolClassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    academic_year_id: uuid.UUID
    grade_level: int
    name: str
    class_type: str
    homeroom_teacher_id: uuid.UUID | None
    homeroom_teacher_name: str | None = None
    room_name: str | None
    capacity: int
    student_count: int = 0


class EnrollmentBatchRequest(BaseModel):
    student_ids: list[uuid.UUID]


class TeacherAssignmentRequest(BaseModel):
    staff_id: uuid.UUID
    subject_name: str = "Chủ nhiệm"
    role_type: str = Field(default="homeroom", pattern=r"^(homeroom|subject)$")


class EnrollmentStudentOut(BaseModel):
    enrollment_id: uuid.UUID
    student_id: uuid.UUID
    student_code: str
    full_name: str
    gender: str
    boarding_enrolled: bool
    status: str
    enrolled_at: datetime
