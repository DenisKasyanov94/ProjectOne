"""Batch — shift production task (TZ §Data models / Batch)."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.data.models._mixins import TimestampMixin


class Batch(TimestampMixin, Base):
    __tablename__ = "batches"
    __table_args__ = (
        # Upload de-duplication by (number, date) pair (B-01, NFR-003).
        UniqueConstraint("batch_number", "batch_date", name="uq_batches_batch_number_batch_date"),
        # Domain rule: a shift cannot end before it starts.
        # Short name: naming_convention adds the ck_batches_ prefix.
        CheckConstraint("shift_end > shift_start", name="shift_end_gt_shift_start"),
        Index("ix_batches_is_closed", "is_closed"),
        Index("ix_batches_batch_number", "batch_number"),
        Index("ix_batches_batch_date", "batch_date"),
        # Auto-close of expired shifts scans by the shift end range.
        Index("ix_batches_shift_start_shift_end", "shift_start", "shift_end"),
        # "Newest first" ordering of the batch list (FR-005).
        Index("ix_batches_created_at_id", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    is_closed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    task_description: Mapped[str] = mapped_column(Text, nullable=False)
    work_center_id: Mapped[int] = mapped_column(
        ForeignKey("work_centers.id", ondelete="RESTRICT"), nullable=False
    )
    shift: Mapped[str] = mapped_column(String(50), nullable=False)
    team: Mapped[str] = mapped_column(String(100), nullable=False)
    batch_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batch_date: Mapped[date] = mapped_column(Date, nullable=False)
    nomenclature: Mapped[str] = mapped_column(String(255), nullable=False)
    ekn_code: Mapped[str] = mapped_column(String(50), nullable=False)
    shift_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    shift_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
