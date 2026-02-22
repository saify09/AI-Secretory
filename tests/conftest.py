import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.config import settings

settings.ENVIRONMENT = "development"
settings.REDIS_URL = "redis://localhost:6379"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
def mock_redis():
    mock = AsyncMock()
    mock.ping.return_value = True
    mock.get_state.return_value = None
    mock.set_state.return_value = None
    mock.acquire_lock.return_value = True
    mock.release_lock.return_value = None
    return mock


@pytest.fixture
def sample_conversation_state():
    return {
        "conversation_id": "test-conv-001",
        "idempotency_key": "test-idem-001",
        "status": "WAITING_FOR_OWNER_APPROVAL",
        "channel": "web",
        "meeting_request": {
            "request_id": "req-001",
            "conversation_id": "test-conv-001",
            "guest_email": "john@acme.com",
            "guest_name": "John Smith",
            "purpose": "Partnership discussion",
            "requested_duration_minutes": 30,
            "channel": "web",
        },
        "guest_profile": {
            "guest_id": "guest-001",
            "name": "John Smith",
            "email": "john@acme.com",
            "company": "Acme Corp",
            "priority": "medium",
            "rag_summary": "New contact. No prior history.",
            "has_history": False,
        },
        "agreed_slot": {
            "start": "2024-02-01T10:00:00Z",
            "end": "2024-02-01T10:30:00Z",
            "timezone": "UTC",
            "slot_id": "slot_001",
        },
        "negotiation_rounds": [],
        "retry_count": 0,
        "hitl_expires_at": "2099-01-01T00:00:00",
    }
