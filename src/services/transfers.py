from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from stamina import retry_context

from src.config import Settings
from src.config import get_settings
from src.database import is_serialization_conflict
from src.database import open_session
from src.models.accounts import Account
from src.models.events import EventType
from src.models.transfers import Transfer
from src.repositories import AccountRepo
from src.repositories import EventRepo
from src.repositories import TransferRepo
from src.services.errors import AccountNotFoundError
from src.services.errors import InsufficientFundsError
from src.services.errors import SameAccountError
from src.services.errors import TooManyRetriesError
from src.services.errors import TransferConflictError


@dataclass(frozen=True)
class TransferResult:
    transfer: Transfer
    created: bool


class TransferService:
    def __init__(self, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        self._max_retries = settings.transfer_max_retries

    async def create(
        self, transfer_id: UUID, from_account_id: UUID, to_account_id: UUID, amount: int
    ) -> TransferResult:
        if from_account_id == to_account_id:
            raise SameAccountError
        async for attempt in retry_context(
            on=is_serialization_conflict,
            attempts=self._max_retries,
            # ten attempts wait about 0.5 s in total, the rest of the budget runs the transaction
            timeout=2,
            wait_initial=0.005,
            wait_max=0.08,
            wait_jitter=0.005,
        ):
            with attempt:
                async with open_session(serializable=True) as session:
                    sender, recipient = await self._lock_accounts(
                        session, from_account_id, to_account_id
                    )
                    transfer = await TransferRepo(session).add_if_absent(
                        transfer_id, from_account_id, to_account_id, amount
                    )
                    if transfer is None:
                        return await self._repeat_result(
                            session, transfer_id, from_account_id, to_account_id, amount
                        )
                    self._move_money(session, sender, recipient, amount, transfer_id)
                    await session.commit()
                    return TransferResult(transfer, created=True)
        raise TooManyRetriesError

    async def _lock_accounts(
        self, session: AsyncSession, from_account_id: UUID, to_account_id: UUID
    ) -> tuple[Account, Account]:
        accounts = await AccountRepo(session).lock([from_account_id, to_account_id])
        sender = accounts.get(from_account_id)
        recipient = accounts.get(to_account_id)
        if sender is None or recipient is None:
            raise AccountNotFoundError
        return sender, recipient

    async def _repeat_result(
        self,
        session: AsyncSession,
        transfer_id: UUID,
        from_account_id: UUID,
        to_account_id: UUID,
        amount: int,
    ) -> TransferResult:
        transfer = await TransferRepo(session).get(transfer_id)
        if (
            transfer.from_account_id != from_account_id
            or transfer.to_account_id != to_account_id
            or transfer.amount != amount
        ):
            raise TransferConflictError
        return TransferResult(transfer, created=False)

    def _move_money(
        self,
        session: AsyncSession,
        sender: Account,
        recipient: Account,
        amount: int,
        transfer_id: UUID,
    ) -> None:
        if sender.balance < amount:
            raise InsufficientFundsError
        events = EventRepo(session)
        sender.balance -= amount
        sender.version += 1
        events.append(
            sender.id,
            version=sender.version,
            event_type=EventType.MONEY_DEBITED,
            amount=-amount,
            transfer_id=transfer_id,
        )
        recipient.balance += amount
        recipient.version += 1
        events.append(
            recipient.id,
            version=recipient.version,
            event_type=EventType.MONEY_CREDITED,
            amount=amount,
            transfer_id=transfer_id,
        )
