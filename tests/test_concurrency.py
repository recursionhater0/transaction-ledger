import logging
from asyncio import gather

import pytest
from httpx import AsyncClient

from tests.conftest import AccountFactory
from tests.test_transfers import transfer_payload


async def test_concurrent_transfers_do_not_overdraw_account(
    client: AsyncClient, accounts: AccountFactory, caplog: pytest.LogCaptureFixture
) -> None:
    warm_sender_id, warm_recipient_id = await accounts(10, 0)
    await client.post("/transfers", json=transfer_payload(warm_sender_id, warm_recipient_id, 10))
    sender_id, recipient_id = await accounts(100, 0)

    with caplog.at_level(logging.WARNING, logger="stamina"):
        responses = await gather(
            *(
                client.post("/transfers", json=transfer_payload(sender_id, recipient_id, 10))
                for _ in range(50)
            )
        )

    created = sum(response.status_code == 201 for response in responses)
    sender = await client.get(f"/accounts/{sender_id}")
    assert created <= 10
    assert sender.json()["balance"] == 100 - 10 * created
    assert [record for record in caplog.records if record.name == "stamina"]


async def test_concurrent_repeat_moves_money_once(
    client: AsyncClient, accounts: AccountFactory
) -> None:
    sender_id, recipient_id = await accounts(100, 0)
    payload = transfer_payload(sender_id, recipient_id, 30)

    responses = await gather(*(client.post("/transfers", json=payload) for _ in range(10)))

    sender = await client.get(f"/accounts/{sender_id}")
    assert sorted(response.status_code for response in responses) == [200] * 9 + [201]
    assert len({response.text for response in responses}) == 1
    assert sender.json()["balance"] == 70
