"""Webhooks: subscription and delivery history (TZ §Data models / Webhook*).

Why `events` is **JSONB** and not `ARRAY(String)`:
- `03-architecture.md` §5.3 fixes `events` and `payload` as `jsonb`.
- Filtering subscriptions by event stays possible without a schema change:
  `events @> '["batch_created"]'::jsonb` (a GIN index can be added by a later
  migration; §5.3 does not require it today).
- One type for both JSON fields means fewer branches in the repository and no
  conversion when a payload is copied into a delivery as-is.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import text

from src.core.database import Base
from src.data.models._mixins import CreatedAtMixin, TimestampMixin

WEBHOOK_STATUSES = ("pending", "success", "failed")
WEBHOOK_STATUS_CHECK = "status IN ({})".format(
    ", ".join(f"'{status}'" for status in WEBHOOK_STATUSES)
)


class WebhookSubscription(TimestampMixin, Base):
    __tablename__ = "webhook_subscriptions"
    __table_args__ = (
        # Short names: naming_convention adds the ck_webhook_subscriptions_ prefix.
        CheckConstraint("retry_count >= 0 AND retry_count <= 10", name="retry_count_range"),
        CheckConstraint("timeout >= 1 AND timeout <= 30", name="timeout_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    # Event types the subscription listens to; the service validates them.
    events: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    # Never returned by any response (NFR-007).
    secret_key: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3, server_default=text("3")
    )
    timeout: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default=text("10")
    )


class WebhookDelivery(CreatedAtMixin, Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        # expands to ck_webhook_deliveries_status_allowed via naming_convention
        CheckConstraint(WEBHOOK_STATUS_CHECK, name="status_allowed"),
        # Delivery history of one subscription (FR-021).
        Index(
            "ix_webhook_deliveries_subscription_id_created_at",
            "subscription_id",
            "created_at",
        ),
        # Selection of failed deliveries to retry (FR-016).
        Index("ix_webhook_deliveries_status_attempts", "status", "attempts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # ADR-12: deleting a subscription cascades to its delivery history.
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey("webhook_subscriptions.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    response_status: Mapped[int | None] = mapped_column(Integer)
    # Text on purpose: the 2000-character cut happens in the service (T-13).
    response_body: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
