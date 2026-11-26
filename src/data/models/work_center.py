"""Work center — shop or production area (TZ §Data models / WorkCenter)."""

from sqlalchemy import Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.data.models._mixins import TimestampMixin


class WorkCenter(TimestampMixin, Base):
    __tablename__ = "work_centers"
    __table_args__ = (
        # identifier must be unique: batch ingestion upserts by this key.
        UniqueConstraint("identifier", name="uq_work_centers_identifier"),
        # TZ asks for a separate index on identifier as well.
        Index("ix_work_centers_identifier", "identifier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    identifier: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
