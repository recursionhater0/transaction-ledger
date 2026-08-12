from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Response
from fastapi import status
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from src.services.errors import ErrorResponse
from src.services.transfers import TransferService

router = APIRouter(
    prefix="/transfers",
    tags=["transfers"],
    responses={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse}},
)


class InputModel(BaseModel):
    transfer_id: UUID
    from_account_id: UUID
    to_account_id: UUID
    amount: int = Field(gt=0, le=2**63 - 1)


class OutputModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_account_id: UUID
    to_account_id: UUID
    amount: int
    created_at: datetime


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {"model": OutputModel},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def create_transfer(
    payload: InputModel,
    response: Response,
    transfers: Annotated[TransferService, Depends()],
) -> OutputModel:
    result = await transfers.create(
        payload.transfer_id,
        payload.from_account_id,
        payload.to_account_id,
        payload.amount,
    )
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return OutputModel.model_validate(result.transfer)
