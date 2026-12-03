from datetime import date, datetime
import uuid

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import AuditFieldsMixin, Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class MealMenu(Base, UUIDPrimaryKeyMixin, TimestampMixin, AuditFieldsMixin):
    """Module 9: Thực đơn bán trú theo ngày/tuần."""

    __tablename__ = "meal_menus"

    menu_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    week_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="published", nullable=False)
    nutrition_summary_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    items: Mapped[list["MealMenuItem"]] = relationship(
        back_populates="menu", cascade="all, delete-orphan", lazy="selectin"
    )


class MealMenuItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "meal_menu_items"

    menu_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("meal_menus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    meal_slot: Mapped[str] = mapped_column(
        String(24), default="lunch", nullable=False
    )  # breakfast | lunch | snack
    dish_name: Mapped[str] = mapped_column(String(200), nullable=False)
    calories_kcal: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    ingredients: Mapped[str | None] = mapped_column(Text, nullable=True)
    allergen_tags: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)

    menu: Mapped["MealMenu"] = relationship(back_populates="items")


class StudentHealthProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 16: Hồ sơ sức khỏe học sinh."""

    __tablename__ = "student_health_profiles"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    blood_type: Mapped[str | None] = mapped_column(String(12), nullable=True)
    allergies_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    chronic_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    vaccination_history_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    last_checkup_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class MedicalVisit(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Module 16: Nhật ký phòng y tế (báo ngay phụ huynh)."""

    __tablename__ = "medical_visits"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visit_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    symptoms: Mapped[str] = mapped_column(Text, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    action_taken: Mapped[str] = mapped_column(Text, nullable=False)
    medication_given: Mapped[str | None] = mapped_column(String(255), nullable=True)
    parent_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handled_by_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True
    )


class HealthCampaign(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "health_campaigns"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    campaign_type: Mapped[str] = mapped_column(
        String(32), default="periodic_checkup", nullable=False
    )  # vaccination | periodic_checkup
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
