"""Batch response schemas (FR-005)."""

from datetime import date

from pydantic import BaseModel, ConfigDict


class BatchListItem(BaseModel):
    """One row of the batch list (`BatchSummary` without nested products)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_number: int
    batch_date: date
    nomenclature: str
    is_closed: bool
    shift: str
    team: str
