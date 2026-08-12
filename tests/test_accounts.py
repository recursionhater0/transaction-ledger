from unittest.mock import ANY

from httpx import AsyncClient

from tests.conftest import AccountFactory
from tests.test_transfers import transfer_payload


async def test_transactions_returns_events_newest_first(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    await client.post("/transfers", json=payload)

    response = await client.get(f"/accounts/{sender_id}/transactions")

    assert response.status_code == 200
    assert response.json() == [
        {
            "version": 2,
            "event_type": "MoneyDebited",
            "amount": -30,
            "transfer_id": payload["transfer_id"],
            "created_at": ANY,
        },
        {
            "version": 1,
            "event_type": "AccountOpened",
            "amount": 100,
            "transfer_id": None,
            "created_at": ANY,
        },
    ]


async def test_invalid_body_returns_validation_error(client: AsyncClient) -> None:
    response = await client.post("/accounts", json={"initial_balance": -1})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
