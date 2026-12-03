from datetime import date, datetime
import uuid

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AdmissionCampaign(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 7: Đợt tuyển sinh Lớp 1 / Chuyển trường."""

    __tablename__ = "admission_campaigns"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_grade_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quota: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    opens_at: Mapped[date] = mapped_column(Date, nullable=False)
    closes_at: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)


class AdmissionApplication(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "admission_applications"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("admission_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    applicant_name: Mapped[str] = mapped_column(String(200), nullable=False)
    dob: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str] = mapped_column(String(16), default="unknown", nullable=False)
    parent_name: Mapped[str] = mapped_column(String(200), nullable=False)
    parent_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    parent_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    application_type: Mapped[str] = mapped_column(
        String(24), default="grade_1", nullable=False
    )  # grade_1 | transfer
    exam_room: Mapped[str | None] = mapped_column(String(32), nullable=True)
    exam_seat: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exam_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default="submitted", nullable=False, index=True
    )  # submitted | exam_scheduled | passed | enrolled | rejected
    created_student_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="SET NULL"), nullable=True
    )
