from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from src.core.exceptions import ResourceNotFoundError, StateConflictError, ValidationError

PROBE_PREFIX = "/api/v1/probe"

probe_router = APIRouter(prefix=PROBE_PREFIX, tags=["probe"])


class ProbePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=50)


@probe_router.post("/echo")
async def probe_echo(payload: ProbePayload) -> dict[str, str]:
    return {"name": payload.name}


@probe_router.get("/missing")
async def probe_missing() -> None:
    raise ResourceNotFoundError("Batch not found", code="batch_not_found")


@probe_router.get("/conflict")
async def probe_conflict() -> None:
    raise StateConflictError("Batch is closed", code="batch_closed")


@probe_router.get("/invalid")
async def probe_invalid() -> None:
    raise ValidationError("Shift end must be after shift start")


@probe_router.get("/boom")
async def probe_boom() -> None:
    raise RuntimeError("probe failure")
