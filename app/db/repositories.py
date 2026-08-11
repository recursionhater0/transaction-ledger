from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Account
from app.db.models import Event
from app.db.models import EventType


class AccountRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, account_id: UUID, balance: int, version: int) -> Account:
        account = Account(id=account_id, balance=balance, version=version)
        self._session.add(account)
        return account

    async def get(self, account_id: UUID) -> Account | None:
        return await self._session.get(Account, account_id)


class EventRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def append(
        self,
        account_id: UUID,
        version: int,
        event_type: EventType,
        amount: int,
        transfer_id: UUID | None = None,
    ) -> None:
        self._session.add(
            Event(
                account_id=account_id,
                version=version,
                event_type=event_type,
                amount=amount,
                transfer_id=transfer_id,
            )
        )
