from typing import Any
from unittest.mock import ANY
from uuid import uuid4

from httpx import AsyncClient

from tests.conftest import AccountFactory


def transfer_payload(from_account_id: str, to_account_id: str, amount: int) -> dict[str, Any]:
    return {
        "transfer_id": str(uuid4()),
        "from_account_id": from_account_id,
        "to_account_id": to_account_id,
        "amount": amount,
    }


async def read_account(client: AsyncClient, account_id: str) -> dict[str, Any]:
    response = await client.get(f"/accounts/{account_id}")
    return dict(response.json())


async def test_create_transfer_returns_created_transfer(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)

    response = await client.post("/transfers", json=payload)

    assert response.status_code == 201
    assert response.json() == {
        "id": payload["transfer_id"],
        "from_account_id": sender_id,
        "to_account_id": recipient_id,
        "amount": 30,
        "created_at": ANY,
    }


async def test_create_transfer_moves_money(client: AsyncClient, accounts: AccountFactory) -> None:
    sender_id, recipient_id = await accounts(100, 0)

    await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 30))

    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["balance"] == 70
    assert recipient["balance"] == 30


async def test_create_transfer_bumps_account_versions(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)

    await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 30))

    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["version"] == 2
    assert recipient["version"] == 2


async def test_repeat_transfer_returns_ok(client: AsyncClient, accounts: AccountFactory) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    await client.post("/transfers", json=payload)

    response = await client.post("/transfers", json=payload)

    assert response.status_code == 200


async def test_repeat_transfer_returns_first_body(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    first = await client.post("/transfers", json=payload)

    second = await client.post("/transfers", json=payload)

    assert second.json() == first.json()


async def test_repeat_transfer_moves_money_once(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    await client.post("/transfers", json=payload)

    await client.post("/transfers", json=payload)

    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["balance"] == 70
    assert recipient["balance"] == 30


async def test_reused_transfer_id_with_other_amount_returns_conflict(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)
    await client.post("/transfers", json=payload)

    response = await client.post("/transfers", json=payload | {"amount": 40})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "transfer_conflict"


async def test_overdraft_returns_conflict(client: AsyncClient, accounts: AccountFactory) -> None:
    sender_id, recipient_id = await accounts(10, 0)

    response = await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 50))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_funds"


async def test_overdraft_moves_no_money(client: AsyncClient, accounts: AccountFactory) -> None:
    sender_id, recipient_id = await accounts(10, 0)

    await client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 50))

    sender = await read_account(client, sender_id)
    recipient = await read_account(client, recipient_id)
    assert sender["balance"] == 10
    assert recipient["balance"] == 0


async def test_same_account_transfer_returns_conflict(client: AsyncClient) -> None:
    account_id = str(uuid4())

    response = await client.post("/transfers", json=transfer_payload(account_id, account_id, 30))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "same_account"


async def test_missing_account_returns_not_found(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, _ = await accounts(100, 0)

    response = await client.post("/transfers", json=transfer_payload(sender_id, str(uuid4()), 30))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "account_not_found"
