from datetime import date, datetime
import uuid

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class InternalTask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 10: Giao việc nội bộ BGH -> Tổ chuyên môn / GV / NV."""

    __tablename__ = "internal_tasks"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assigned_to_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    department: Mapped[str | None] = mapped_column(String(64), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="todo", nullable=False, index=True
    )  # todo | in_progress | submitted | completed
    evidence_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SchoolEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 12: Sự kiện & Dã ngoại (Xác nhận phụ huynh & Điểm danh)."""

    __tablename__ = "school_events"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requires_parent_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    target_grade_levels_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)


class EventRegistration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "event_registrations"
    __table_args__ = (UniqueConstraint("event_id", "student_id", name="uq_event_student"),)

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("school_events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("parent_profiles.id", ondelete="SET NULL"), nullable=True
    )
    consent_status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False
    )  # pending | approved | declined
    attended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Club(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 21: Câu lạc bộ & Ngoại khóa sau giờ học."""

    __tablename__ = "clubs"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="stem", nullable=False)
    coach_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True
    )
    schedule_text: Mapped[str] = mapped_column(String(200), nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)


class ClubEnrollment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "club_enrollments"
    __table_args__ = (UniqueConstraint("club_id", "student_id", name="uq_club_student"),)

    club_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clubs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("parent_profiles.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)


class ClubAttendance(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "club_attendance"
    __table_args__ = (UniqueConstraint("club_id", "student_id", "session_date", name="uq_club_att"),)

    club_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clubs.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="present", nullable=False)
