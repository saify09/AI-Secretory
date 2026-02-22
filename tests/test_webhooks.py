import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_health_live(client):
    resp = await client.get("/health/live")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_web_inbound(client):
    with patch("app.api.routes_voice.get_redis_store") as mock_redis_factory, \
         patch("app.api.routes_voice.get_queue_service") as mock_queue_factory, \
         patch("app.api.routes_voice.get_idempotency_handler") as mock_idem_factory:

        mock_redis = AsyncMock()
        mock_redis.set_state = AsyncMock()
        mock_redis_factory.return_value = mock_redis

        mock_queue = AsyncMock()
        mock_queue.enqueue_conversation = AsyncMock()
        mock_queue_factory.return_value = mock_queue

        mock_idem = AsyncMock()
        mock_idem.is_duplicate.return_value = False
        mock_idem.mark_processed = AsyncMock()
        mock_idem_factory.return_value = mock_idem

        resp = await client.post("/webhook/web", json={
            "guest_name": "Jane Doe",
            "guest_email": "jane@example.com",
            "purpose": "Product partnership discussion",
            "idempotency_key": "test-idem-xyz",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "accepted"
        assert "conversation_id" in data


@pytest.mark.asyncio
async def test_web_inbound_duplicate(client):
    with patch("app.api.routes_voice.get_idempotency_handler") as mock_idem_factory:
        mock_idem = AsyncMock()
        mock_idem.is_duplicate.return_value = True
        mock_idem_factory.return_value = mock_idem

        resp = await client.post("/webhook/web", json={
            "guest_name": "Jane Doe",
            "guest_email": "jane@example.com",
            "purpose": "Test",
            "idempotency_key": "duplicate-key",
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "duplicate"
