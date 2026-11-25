"""The suite cannot reach the network (T-BE-05.03, CA-F6-T-02, RF-F6-T.2).

The guard is the session fixture ``network_attempts`` of ``conftest.py``.
"""

import httpx
import pytest

BLOCKED = "blocked in tests"


async def test_a_real_async_httpx_connection_fails_and_is_recorded(network_attempts):
    # spec 005 CA-F6-T-02
    async with httpx.AsyncClient() as client:
        with pytest.raises(httpx.ConnectError, match=BLOCKED):
            await client.get("https://api.example.com/v1/chat/completions")
    assert network_attempts == ["GET api.example.com"]
    network_attempts.clear()  # provoked on purpose


async def test_the_block_is_an_httpx_error_so_production_handlers_still_run(
    network_attempts,
):
    # code that catches ``httpx.HTTPError`` degrades as it would with no network
    async with httpx.AsyncClient() as client:
        with pytest.raises(httpx.HTTPError):
            await client.post("http://127.0.0.1:9/", json={})
    assert network_attempts == ["POST 127.0.0.1"]
    network_attempts.clear()


def test_a_real_sync_httpx_connection_fails_and_is_recorded(network_attempts):
    with httpx.Client() as client, pytest.raises(httpx.ConnectError, match=BLOCKED):
        client.get("https://api.example.com/")
    assert network_attempts == ["GET api.example.com"]
    network_attempts.clear()


async def test_a_client_over_a_mock_transport_still_works(network_attempts):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": 1}))
    async with httpx.AsyncClient(transport=transport) as client:
        response = await client.get("https://api.example.com/")
    assert response.json() == {"ok": 1}
    assert network_attempts == []


async def test_the_attempts_list_starts_empty_in_each_test(network_attempts):
    assert network_attempts == []
