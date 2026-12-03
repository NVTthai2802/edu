from datetime import date, datetime
import uuid

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TimetableSlot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 11: Thời khóa biểu theo lớp & giáo viên."""

    __tablename__ = "timetable_slots"

    class_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 2=Mon .. 7=Sat
    period_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..8
    room_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class SchoolCalendarEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 11: Lịch công tác tuần & lịch kiểm tra định kỳ."""

    __tablename__ = "school_calendar_events"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(
        String(32), default="weekly_work", nullable=False
    )  # weekly_work | periodic_exam | holiday
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    target_scope: Mapped[str] = mapped_column(String(64), default="school", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
