from typing import Annotated
from typing import Literal

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from accounts.api.dependencies import get_engine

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
async def health(
    engine: Annotated[AsyncEngine, Depends(get_engine)],
) -> HealthyResponse | JSONResponse:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=UnavailableResponse().model_dump(),
        )
    return HealthyResponse()
