"""Product — a single unit with a globally unique code (TZ §Data models / Product)."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.data.models._mixins import CreatedAtMixin


class Product(CreatedAtMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        # The code is unique across the whole system, not within a batch.
        UniqueConstraint("unique_code", name="uq_products_unique_code"),
        Index("ix_products_unique_code", "unique_code"),
        # Serves batch_id lookups (leading column) and per-batch aggregation counts.
        Index("ix_products_batch_id_is_aggregated", "batch_id", "is_aggregated"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unique_code: Mapped[str] = mapped_column(String(255), nullable=False)
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("batches.id", ondelete="RESTRICT"), nullable=False
    )
    is_aggregated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    aggregated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
