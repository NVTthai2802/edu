import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import AuditFieldsMixin, Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Subject(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subjects"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_graded_with_score: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Textbook(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "textbooks"
    __table_args__ = (
        UniqueConstraint("code", "grade_level", "subject_id", name="uq_textbook_code_grade_subj"),
    )

    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # kntt | canh_dieu | chan_troi
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    publisher: Mapped[str] = mapped_column(String(120), nullable=False)
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )


class TextbookLesson(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "textbook_lessons"

    textbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbooks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    lesson_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    objectives_summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class KnowledgeComponent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Khung Yêu cầu cần đạt (YCCĐ) CT GDPT 2018 tách rời khỏi bộ SGK."""

    __tablename__ = "knowledge_components"

    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    prerequisite_kc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_components.id", ondelete="SET NULL"), nullable=True
    )


class LessonKCMap(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "lesson_kc_map"
    __table_args__ = (UniqueConstraint("textbook_lesson_id", "kc_id", name="uq_lesson_kc"),)

    textbook_lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_lessons.id", ondelete="CASCADE"), nullable=False
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_components.id", ondelete="CASCADE"), nullable=False
    )


class Activity(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, AuditFieldsMixin):
    """Module 6: 8 Interactive JSON Templates."""

    __tablename__ = "activities"

    kc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_components.id", ondelete="CASCADE"), nullable=False, index=True
    )
    textbook_lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_lessons.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    template_type: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )  # multiple_choice | math_step_solver | drag_drop_classify | fill_blank_sequence | camera_hand_count | camera_air_draw | reading_aloud | notebook_snapshot
    difficulty_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="published", nullable=False, index=True
    )  # draft | pending_review | published
    created_by_ai: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class LessonPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Module 26: Giáo án Công văn 2345 & Luồng Tổ trưởng duyệt."""

    __tablename__ = "lesson_plans"

    teacher_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    textbook_lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_lessons.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    cv2345_sections_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False, index=True
    )  # draft | pending_review | approved | changes_requested
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    shared_in_school: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
