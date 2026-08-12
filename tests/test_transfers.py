from typing import Any
from uuid import uuid4

from httpx import AsyncClient


async def open_account(client: AsyncClient, balance: int) -> str:
    response = await client.post("/accounts", json={"initial_balance": balance})
    assert response.status_code == 201
    return str(response.json()["id"])


async def read_account(client: AsyncClient, account_id: str) -> dict[str, Any]:
    response = await client.get(f"/accounts/{account_id}")
    assert response.status_code == 200
    return dict(response.json())


def transfer_payload(from_account_id: str, to_account_id: str, amount: int) -> dict[str, Any]:
    return {
        "transfer_id": str(uuid4()),
        "from_account_id": from_account_id,
        "to_account_id": to_account_id,
        "amount": amount,
    }


async def test_create_transfer(client: AsyncClient) -> None:
    sender_id = await open_account(client, 100)
    recipient_id = await open_account(client, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)

    response = await client.post("/transfers", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == payload["transfer_id"]
    assert body["from_account_id"] == sender_id
    assert body["to_account_id"] == recipient_id
    assert body["amount"] == 30
    assert body["created_at"]
    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["balance"] == 70
    assert recipient["balance"] == 30
    assert sender["version"] == 2
    assert recipient["version"] == 2


async def test_repeat_transfer_is_idempotent(client: AsyncClient) -> None:
    sender_id = await open_account(client, 100)
    recipient_id = await open_account(client, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    first = await client.post("/transfers", json=payload)

    second = await client.post("/transfers", json=payload)

    assert second.status_code == 200
    assert second.json() == first.json()
    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["balance"] == 70
    assert recipient["balance"] == 30


async def test_reused_transfer_id_with_other_values(client: AsyncClient) -> None:
    sender_id = await open_account(client, 100)
    recipient_id = await open_account(client, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    await client.post("/transfers", json=payload)

    response = await client.post("/transfers", json=payload | {"amount": 40})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "transfer_conflict"
    sender = await read_account(client, sender_id)
    assert sender["balance"] == 70


async def test_overdraft(client: AsyncClient) -> None:
    sender_id = await open_account(client, 10)
    recipient_id = await open_account(client, 0)

    response = await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 50))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_funds"
    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["balance"] == 10
    assert recipient["balance"] == 0


async def test_same_account(client: AsyncClient) -> None:
    account_id = str(uuid4())

    response = await client.post("/transfers", json=transfer_payload(account_id, account_id, 30))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "same_account"


async def test_missing_account(client: AsyncClient) -> None:
    sender_id = await open_account(client, 100)

    response = await client.post("/transfers", json=transfer_payload(sender_id, str(uuid4()), 30))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "account_not_found"
    sender = await read_account(client, sender_id)
    assert sender["balance"] == 100
