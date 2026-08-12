from uuid import UUID
from uuid import uuid7

from app.database import SessionFactory
from app.database import transaction
from app.models.accounts import Account
from app.models.events import EventType
from app.repositories import AccountRepo
from app.repositories import EventRepo
from app.services.errors import AccountNotFoundError


class AccountService:
    def __init__(self, session_factory: SessionFactory) -> None:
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

    async def get(self, account_id: UUID) -> Account:
        async with transaction(self._session_factory) as session:
            account = await AccountRepo(session).get(account_id)
            if account is None:
                raise AccountNotFoundError
            return account
