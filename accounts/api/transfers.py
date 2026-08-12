from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Response
from fastapi import status
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from accounts.api.dependencies import get_transfer_service
from accounts.services.errors import AccountNotFoundError
from accounts.services.errors import InsufficientFundsError
from accounts.services.errors import SameAccountError
from accounts.services.errors import TransferConflictError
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
    transfers: Annotated[TransferService, Depends(get_transfer_service)],
) -> TransferResponse:
    try:
        result = await transfers.create(
            payload.transfer_id,
            payload.from_account_id,
            payload.to_account_id,
            payload.amount,
        )
    except AccountNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Account not found"
        ) from None
    except SameAccountError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Transfer to the same account"
        ) from None
    except TransferConflictError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transfer id is already used with other values",
        ) from None
    except InsufficientFundsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account balance is too low for this transfer",
        ) from None
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return TransferResponse.model_validate(result.transfer)
