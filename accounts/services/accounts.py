from uuid import UUID
from uuid import uuid7

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker

from accounts.database import transaction
from accounts.models.accounts import Account
from accounts.models.events import EventType
from accounts.repositories import AccountRepo
from accounts.repositories import EventRepo


class AccountService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def open(self, initial_balance: int) -> Account:
        async with transaction(self._session_factory) as session:
            accounts = AccountRepo(session)
            events = EventRepo(session)
            account = accounts.add(uuid7(), balance=initial_balance, version=1)
            events.append(
                account.id,
                version=account.version,
                event_type=EventType.ACCOUNT_OPENED,
                amount=account.balance,
            )
            await session.commit()
            return account

    async def get(self, account_id: UUID) -> Account | None:
        async with transaction(self._session_factory) as session:
            return await AccountRepo(session).get(account_id)
