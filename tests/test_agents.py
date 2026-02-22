import pytest
from unittest.mock import AsyncMock, patch
from app.agents.supervisor import SupervisorAgent
from app.agents.compliance_agent import ComplianceAgent
from app.models.enums import ConversationStatus


@pytest.mark.asyncio
async def test_supervisor_init_state():
    agent = SupervisorAgent()
    state = {
        "conversation_id": "test-001",
        "idempotency_key": "key-001",
        "status": ConversationStatus.INIT,
        "error_message": None,
        "retry_count": 0,
        "meeting_request": None,
        "guest_profile": None,
        "owner_preferences": None,
        "available_slots": [],
        "agreed_slot": None,
        "negotiation_rounds": [],
        "negotiation_complete": False,
        "hitl_summary": None,
        "hitl_expires_at": None,
        "approval_decision": None,
        "compliance_passed": False,
        "compliance_reason": None,
        "should_research": False,
        "should_check_compliance": False,
        "should_check_availability": False,
        "should_negotiate": False,
        "should_notify_hitl": False,
        "messages": [],
    }
    result = await agent.run(state)
    assert result["status"] == ConversationStatus.RESEARCHING_GUEST
    assert result["should_research"] is True


@pytest.mark.asyncio
async def test_compliance_blocked_keyword():
    agent = ComplianceAgent()
    state = {
        "conversation_id": "test-002",
        "meeting_request": {"purpose": "cold outreach for our new product"},
        "guest_profile": {"priority": "medium", "has_history": False},
        "owner_preferences": {"blocked_categories": [], "auto_reject_unknown": False},
    }
    result = await agent.run(state)
    assert result["compliance_passed"] is False
    assert "blocked" in result["compliance_reason"].lower()


@pytest.mark.asyncio
async def test_compliance_passes_normal():
    agent = ComplianceAgent()
    state = {
        "conversation_id": "test-003",
        "meeting_request": {"purpose": "Q2 partnership strategy review"},
        "guest_profile": {"priority": "medium", "has_history": True},
        "owner_preferences": {"blocked_categories": [], "auto_reject_unknown": False},
    }
    result = await agent.run(state)
    assert result["compliance_passed"] is True


@pytest.mark.asyncio
async def test_research_agent_fallback():
    """Research agent should gracefully fall back when RAG is unavailable."""
    from app.agents.research_agent import ResearchAgent
    with patch("app.agents.research_agent.get_rag_pipeline") as mock_rag_factory:
        mock_rag = AsyncMock()
        mock_rag.research_guest.return_value = {
            "rag_summary": "No history found for John (john@acme.com). Treat as new contact.",
            "context_docs": 0,
            "has_history": False,
        }
        mock_rag_factory.return_value = mock_rag

        agent = ResearchAgent()
        state = {
            "conversation_id": "test-004",
            "meeting_request": {
                "guest_email": "john@acme.com",
                "guest_name": "John Smith",
                "purpose": "Partnership",
                "channel": "web",
                "conversation_id": "test-004",
            },
        }
        result = await agent.run(state)
        assert result["guest_profile"]["name"] == "John Smith"
        assert result["guest_profile"]["email"] == "john@acme.com"
        assert result["status"] == ConversationStatus.EVALUATING_PRIORITY
