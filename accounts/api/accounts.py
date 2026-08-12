from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import status
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from accounts.api.dependencies import get_account_service
from accounts.services.accounts import AccountService

router = APIRouter(prefix="/accounts", tags=["accounts"])


class OpenAccountRequest(BaseModel):
    initial_balance: int = Field(default=0, ge=0, le=2**63 - 1)


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    balance: int
    version: int


@router.post("", status_code=status.HTTP_201_CREATED)
async def open_account(
    payload: OpenAccountRequest,
    accounts: Annotated[AccountService, Depends(get_account_service)],
) -> AccountResponse:
    return AccountResponse.model_validate(await accounts.open(payload.initial_balance))


@router.get("/{account_id}")
async def read_account(
    account_id: UUID,
    accounts: Annotated[AccountService, Depends(get_account_service)],
) -> AccountResponse:
    account = await accounts.get(account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    return AccountResponse.model_validate(account)
