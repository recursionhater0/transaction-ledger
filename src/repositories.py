from collections.abc import Collection
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.accounts import Account
from src.models.events import Event
from src.models.events import EventType
from src.models.transfers import Transfer


class AccountRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, account_id: UUID, balance: int, version: int) -> Account:
        account = Account(id=account_id, balance=balance, version=version)
        self._session.add(account)
        return account

    async def get(self, account_id: UUID) -> Account | None:
        return await self._session.get(Account, account_id)

    async def lock(self, account_ids: Collection[UUID]) -> dict[UUID, Account]:
        statement = (
            select(Account)
            .where(Account.id.in_(account_ids))
            .order_by(Account.id)
            .with_for_update()
        )
        return {account.id: account for account in await self._session.scalars(statement)}


class EventRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_newest(self, account_id: UUID, limit: int) -> Sequence[Event]:
        statement = (
            select(Event)
            .where(Event.account_id == account_id)
            .order_by(Event.version.desc())
            .limit(limit)
        )
        return (await self._session.scalars(statement)).all()

    def append(
        self,
        account_id: UUID,
        version: int,
        event_type: EventType,
        amount: int,
        transfer_id: UUID | None = None,
    ) -> None:
        """Append only table"""
        self._session.add(
            Event(
                account_id=account_id,
                version=version,
                event_type=event_type,
                amount=amount,
                transfer_id=transfer_id,
            )
        )


class TransferRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_if_absent(
        self, transfer_id: UUID, from_account_id: UUID, to_account_id: UUID, amount: int
    ) -> Transfer | None:
        statement = (
            insert(Transfer)
            .values(
                id=transfer_id,
                from_account_id=from_account_id,
                to_account_id=to_account_id,
                amount=amount,
            )
            .on_conflict_do_nothing(index_elements=[Transfer.id])
            .returning(Transfer)
        )
        return (await self._session.scalars(statement)).one_or_none()

    async def get(self, transfer_id: UUID) -> Transfer:
        statement = select(Transfer).where(Transfer.id == transfer_id)
        return (await self._session.scalars(statement)).one()
