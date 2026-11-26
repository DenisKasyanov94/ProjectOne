"""initial schema: work_centers, batches, products, webhook subscriptions/deliveries

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-26

Matches `src/data/models/*` (TZ §Data models, 03-architecture §5). Written by
hand because autogeneration needs a live PostgreSQL, which this environment
lacks. Model/migration drift is guarded by `tests/integration/test_schema.py`,
which compares object names from `Base.metadata` with the offline SQL of this
revision.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "work_centers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("identifier", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_work_centers"),
        sa.UniqueConstraint("identifier", name="uq_work_centers_identifier"),
    )
    op.create_index("ix_work_centers_identifier", "work_centers", ["identifier"], unique=False)

    op.create_table(
        "batches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "is_closed", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("task_description", sa.Text(), nullable=False),
        sa.Column("work_center_id", sa.Integer(), nullable=False),
        sa.Column("shift", sa.String(length=50), nullable=False),
        sa.Column("team", sa.String(length=100), nullable=False),
        sa.Column("batch_number", sa.Integer(), nullable=False),
        sa.Column("batch_date", sa.Date(), nullable=False),
        sa.Column("nomenclature", sa.String(length=255), nullable=False),
        sa.Column("ekn_code", sa.String(length=50), nullable=False),
        sa.Column("shift_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("shift_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "shift_end > shift_start", name=op.f("ck_batches_shift_end_gt_shift_start")
        ),
        sa.ForeignKeyConstraint(
            ["work_center_id"],
            ["work_centers.id"],
            name="fk_batches_work_center_id_work_centers",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_batches"),
        sa.UniqueConstraint(
            "batch_number", "batch_date", name="uq_batches_batch_number_batch_date"
        ),
    )
    op.create_index("ix_batches_batch_date", "batches", ["batch_date"], unique=False)
    op.create_index("ix_batches_batch_number", "batches", ["batch_number"], unique=False)
    op.create_index(
        "ix_batches_created_at_id", "batches", ["created_at", "id"], unique=False
    )
    op.create_index("ix_batches_is_closed", "batches", ["is_closed"], unique=False)
    op.create_index(
        "ix_batches_shift_start_shift_end", "batches", ["shift_start", "shift_end"], unique=False
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unique_code", sa.String(length=255), nullable=False),
        sa.Column("batch_id", sa.Integer(), nullable=False),
        sa.Column(
            "is_aggregated", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("aggregated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["batches.id"],
            name="fk_products_batch_id_batches",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_products"),
        sa.UniqueConstraint("unique_code", name="uq_products_unique_code"),
    )
    op.create_index(
        "ix_products_batch_id_is_aggregated",
        "products",
        ["batch_id", "is_aggregated"],
        unique=False,
    )
    op.create_index("ix_products_unique_code", "products", ["unique_code"], unique=False)

    op.create_table(
        "webhook_subscriptions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("events", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("secret_key", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.true(), nullable=False
        ),
        sa.Column("retry_count", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("timeout", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "retry_count >= 0 AND retry_count <= 10",
            name=op.f("ck_webhook_subscriptions_retry_count_range"),
        ),
        sa.CheckConstraint(
            "timeout >= 1 AND timeout <= 30",
            name=op.f("ck_webhook_subscriptions_timeout_range"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_webhook_subscriptions"),
    )

    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("subscription_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'success', 'failed')",
            name=op.f("ck_webhook_deliveries_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["subscription_id"],
            ["webhook_subscriptions.id"],
            name="fk_webhook_deliveries_subscription_id_webhook_subscriptions",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_webhook_deliveries"),
    )
    op.create_index(
        "ix_webhook_deliveries_status_attempts",
        "webhook_deliveries",
        ["status", "attempts"],
        unique=False,
    )
    op.create_index(
        "ix_webhook_deliveries_subscription_id_created_at",
        "webhook_deliveries",
        ["subscription_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    # Indexes are dropped together with their tables; reverse of creation order (FKs).
    op.drop_table("webhook_deliveries")
    op.drop_table("webhook_subscriptions")
    op.drop_table("products")
    op.drop_table("batches")
    op.drop_table("work_centers")
