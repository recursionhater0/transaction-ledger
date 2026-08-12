from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from accounts.config import Settings
from accounts.config import get_settings
from accounts.database import SessionFactory
from accounts.database import retry_on_conflict
from accounts.database import transaction
from accounts.models.events import EventType
from accounts.models.transfers import Transfer
from accounts.repositories import AccountRepo
from accounts.repositories import EventRepo
from accounts.repositories import TransferRepo
from accounts.services.errors import AccountNotFoundError
from accounts.services.errors import InsufficientFundsError
from accounts.services.errors import SameAccountError
from accounts.services.errors import TransferConflictError


@dataclass(frozen=True)
class TransferResult:
    transfer: Transfer
    created: bool


def _max_retries(settings: Annotated[Settings, Depends(get_settings)]) -> int:
    return settings.transfer_max_retries


class TransferService:
    def __init__(
        self, session_factory: SessionFactory, max_retries: Annotated[int, Depends(_max_retries)]
    ) -> None:
        self._session_factory = session_factory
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
        async with transaction(self._session_factory, serializable=True) as session:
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
