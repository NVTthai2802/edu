from datetime import datetime
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


# ---------------------------------------------------------------------------
# Future Module 8: Quản lý Xe bus (Backlog Đợt 4)
# ---------------------------------------------------------------------------
class BusRoute(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bus_routes"

    route_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    vehicle_plate: Mapped[str | None] = mapped_column(String(32), nullable=True)
    driver_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    monitor_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True
    )
    stops_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)


class BusAssignment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bus_assignments"

    route_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bus_routes.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    pickup_stop: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BusBoardingLog(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "bus_boarding_logs"

    route_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bus_routes.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    direction: Mapped[str] = mapped_column(String(16), default="pickup", nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), default="board", nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Future Module 17: Thu, Công nợ & Thanh toán Online (Backlog Đợt 4)
# ---------------------------------------------------------------------------
class FeeScheduleFuture(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_schedules_future"

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    amount_vnd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(24), default="monthly", nullable=False)


class StudentInvoiceFuture(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "student_invoices_future"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    invoice_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    total_amount_vnd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    paid_amount_vnd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="draft", nullable=False)
    line_items_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)


class PaymentTransactionFuture(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "payment_transactions_future"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_invoices_future.id", ondelete="CASCADE"), nullable=False
    )
    gateway: Mapped[str] = mapped_column(String(32), default="payos_vietqr", nullable=False)
    amount_vnd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    external_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    raw_webhook_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
