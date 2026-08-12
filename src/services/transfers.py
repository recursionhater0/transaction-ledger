from collections.abc import AsyncIterable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import Error as PsycopgError
from sqlalchemy.exc import DBAPIError
from stamina import Attempt
from stamina import retry_context

from src.config import Settings
from src.config import get_settings
from src.database import transaction
from src.models.events import EventType
from src.models.transfers import Transfer
from src.repositories import AccountRepo
from src.repositories import EventRepo
from src.repositories import TransferRepo
from src.services.errors import AccountNotFoundError
from src.services.errors import InsufficientFundsError
from src.services.errors import SameAccountError
from src.services.errors import TransferConflictError


@dataclass(frozen=True)
class TransferResult:
    transfer: Transfer
    created: bool


def is_serialization_conflict(error: Exception) -> bool:
    if not isinstance(error, DBAPIError) or not isinstance(error.orig, PsycopgError):
        return False
    # 40001 is serialization_failure, 40P01 is deadlock_detected
    return error.orig.sqlstate in {"40001", "40P01"}


def retry_on_conflict(max_retries: int) -> AsyncIterable[Attempt]:
    return retry_context(
        on=is_serialization_conflict,
        attempts=max_retries,
        # ten attempts wait about 0.5 s in total, the rest of the budget runs the transaction
        timeout=2,
        wait_initial=0.005,
        wait_max=0.08,
        wait_jitter=0.005,
    )


def _max_retries(settings: Annotated[Settings, Depends(get_settings)]) -> int:
    return settings.transfer_max_retries


class TransferService:
    def __init__(self, max_retries: Annotated[int, Depends(_max_retries)]) -> None:
        self._max_retries = max_retries

    async def create(
        self, transfer_id: UUID, from_account_id: UUID, to_account_id: UUID, amount: int
    ) -> TransferResult:
        if from_account_id == to_account_id:
            raise SameAccountError
        async for attempt in retry_on_conflict(self._max_retries):
            with attempt:
                return await self._create_once(transfer_id, from_account_id, to_account_id, amount)
        raise AssertionError("unreachable")

    async def _create_once(
        self, transfer_id: UUID, from_account_id: UUID, to_account_id: UUID, amount: int
    ) -> TransferResult:
        async with transaction(serializable=True) as session:
            accounts = await AccountRepo(session).lock([from_account_id, to_account_id])
            sender = accounts.get(from_account_id)
            recipient = accounts.get(to_account_id)
            if sender is None or recipient is None:
                raise AccountNotFoundError
            transfers = TransferRepo(session)
            transfer = await transfers.add_if_absent(
                transfer_id, from_account_id, to_account_id, amount
            )
            if transfer is None:
                stored = await transfers.get_stored(transfer_id)
                if (
                    stored.from_account_id != from_account_id
                    or stored.to_account_id != to_account_id
                    or stored.amount != amount
                ):
                    raise TransferConflictError
                return TransferResult(stored, created=False)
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
            await session.commit()
            return TransferResult(transfer, created=True)
