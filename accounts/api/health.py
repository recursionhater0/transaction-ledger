from typing import Annotated
from typing import Literal

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from accounts.services.health import HealthService

router = APIRouter(tags=["health"])


class HealthyResponse(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["ok"] = "ok"


class UnavailableResponse(BaseModel):
    status: Literal["unavailable"] = "unavailable"
    database: Literal["unavailable"] = "unavailable"


@router.get(
    "/health",
    response_model=HealthyResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": UnavailableResponse}},
)
async def read_health(
    health: Annotated[HealthService, Depends()],
) -> HealthyResponse | JSONResponse:
    if not await health.is_database_reachable():
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=UnavailableResponse().model_dump(),
        )
    return HealthyResponse()
