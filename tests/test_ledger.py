from httpx import AsyncClient
from sqlalchemy import func
from sqlalchemy import select

from src.database import open_session
from src.models.events import Event
from src.models.events import EventType
from tests.conftest import AccountFactory
from tests.test_transfers import transfer_payload


async def test_journal_sums_to_opened_amounts(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 50)
    await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 30))
    await client.post("/transfers", json=transfer_payload(recipient_id, sender_id, 20))
    await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 1000))

    async with open_session() as session:
        total = await session.scalar(select(func.sum(Event.amount)))
        opened = await session.scalar(
            select(func.sum(Event.amount)).where(Event.event_type == EventType.ACCOUNT_OPENED)
        )

    assert total == opened
    assert opened == 150
