from collections.abc import Sequence
from uuid import UUID
from uuid import uuid7

from src.database import open_session
from src.models.accounts import Account
from src.models.events import Event
from src.models.events import EventType
from src.repositories import AccountRepo
from src.repositories import EventRepo
from src.services.errors import AccountNotFoundError


class AccountService:
    async def create(self, initial_balance: int) -> Account:
        async with open_session() as session:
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
        async with open_session() as session:
            account = await AccountRepo(session).get(account_id)
            if account is None:
                raise AccountNotFoundError
            return account

    async def list_events(self, account_id: UUID) -> Sequence[Event]:
        async with open_session() as session:
            events = await EventRepo(session).list_newest(account_id, limit=100)
            if not events:
                raise AccountNotFoundError
            return events
