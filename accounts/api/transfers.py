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

from accounts.services.transfers import TransferService

router = APIRouter(prefix="/transfers", tags=["transfers"])


class CreateTransferRequest(BaseModel):
    transfer_id: UUID
    from_account_id: UUID
    to_account_id: UUID
    amount: int = Field(gt=0, le=2**63 - 1)


class TransferResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_account_id: UUID
    to_account_id: UUID
    amount: int
    created_at: datetime


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_200_OK: {"model": TransferResponse}},
)
async def create_transfer(
    payload: CreateTransferRequest,
    response: Response,
    transfers: Annotated[TransferService, Depends()],
) -> TransferResponse:
    result = await transfers.create(
        payload.transfer_id,
        payload.from_account_id,
        payload.to_account_id,
        payload.amount,
    )
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return TransferResponse.model_validate(result.transfer)
