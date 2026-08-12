from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from src.models.events import EventType
from src.services.accounts import AccountService
from src.services.errors import ErrorResponse

router = APIRouter(
    prefix="/accounts",
    tags=["accounts"],
    responses={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse}},
)


class AccountInputModel(BaseModel):
    initial_balance: int = Field(default=0, ge=0, le=2 ** 63 - 1)


class AccountOutputModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    balance: int
    version: int


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_account(
    payload: AccountInputModel,
    accounts: Annotated[AccountService, Depends()],
) -> AccountOutputModel:
    account = await accounts.create(payload.initial_balance)
    return AccountOutputModel.model_validate(account)


@router.get("/{account_id}", responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}})
async def read_account(
    account_id: UUID,
    accounts: Annotated[AccountService, Depends()],
) -> AccountOutputModel:
    account = await accounts.get(account_id)
    return AccountOutputModel.model_validate(account)


class TransactionOutputModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    event_type: EventType
    amount: int
    transfer_id: UUID | None
    created_at: datetime


@router.get(
    "/{account_id}/transactions",
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
async def read_account_transactions(
    account_id: UUID,
    accounts: Annotated[AccountService, Depends()],
) -> list[TransactionOutputModel]:
    events = await accounts.list_events(account_id)
    return [TransactionOutputModel.model_validate(event) for event in events]
