"""
LangGraph node functions and edge routing logic.
"""
import logging
from datetime import datetime, timedelta
from app.graph.state import GraphState
from app.agents.supervisor import SupervisorAgent
from app.agents.research_agent import ResearchAgent
from app.agents.compliance_agent import ComplianceAgent
from app.agents.scheduling_agent import SchedulingAgent
from app.agents.negotiation_agent import NegotiationAgent
from app.models.enums import ConversationStatus, ApprovalAction
from app.config import settings

logger = logging.getLogger(__name__)


# ── Node Functions ─────────────────────────────────────────────────────────────

async def supervisor_node(state: GraphState) -> GraphState:
    return await SupervisorAgent().run(state)


async def research_node(state: GraphState) -> GraphState:
    agent = ResearchAgent()
    try:
        result = await agent.run(state)
        result["should_research"] = False
        result["should_check_compliance"] = True
        return result
    except Exception as e:
        ns = dict(state)
        ns["retry_count"] = state.get("retry_count", 0) + 1
        ns["error_message"] = str(e)
        if ns["retry_count"] >= state.get("max_retries", 3):
            ns["status"] = ConversationStatus.FAILED
        return ns


async def compliance_node(state: GraphState) -> GraphState:
    result = await ComplianceAgent().run(state)
    result["should_check_compliance"] = False
    if result.get("compliance_passed"):
        result["should_check_availability"] = True
        result["status"] = ConversationStatus.CHECKING_AVAILABILITY
    else:
        result["status"] = ConversationStatus.REJECTED
    return result


async def scheduling_node(state: GraphState) -> GraphState:
    try:
        result = await SchedulingAgent().run(state)
        result["should_check_availability"] = False
        if result.get("available_slots"):
            result["should_negotiate"] = True
            result["status"] = ConversationStatus.NEGOTIATING_TIME
        else:
            result["status"] = ConversationStatus.REGRET_SENT
        return result
    except Exception as e:
        ns = dict(state)
        ns["retry_count"] = state.get("retry_count", 0) + 1
        ns["error_message"] = str(e)
        if ns["retry_count"] >= 3:
            ns["status"] = ConversationStatus.FAILED
        return ns


async def negotiation_node(state: GraphState) -> GraphState:
    result = await NegotiationAgent().run(state)
    result["should_negotiate"] = False
    return result


async def hitl_notify_node(state: GraphState) -> GraphState:
    """
    HITL node: persist state, notify owner, and use LangGraph interrupt to pause.
    """
    try:
        from langgraph.types import interrupt
    except ImportError:
        logger.warning("LangGraph interrupt not available — simulating auto-approve in dev")
        ns = dict(state)
        ns["approval_decision"] = {"action": "approve", "owner_id": settings.OWNER_ID, "reason": "dev_auto_approve"}
        ns["status"] = ConversationStatus.CONFIRMED
        return ns

    guest = state.get("guest_profile", {})
    slot = state.get("agreed_slot", {})

    summary = (
        f"Meeting Request Summary\n"
        f"Guest: {guest.get('name')} ({guest.get('company', 'Unknown')})\n"
        f"Priority: {guest.get('priority', 'medium')}\n"
        f"Research: {guest.get('rag_summary', 'No history')[:200]}\n"
        f"Slot: {slot.get('start')} — {slot.get('end')}\n"
        f"Purpose: {state.get('meeting_request', {}).get('purpose', 'Not specified')}"
    )

    expires_at = (datetime.utcnow() + timedelta(hours=settings.HITL_TIMEOUT_HOURS)).isoformat()

    # Fire-and-forget n8n notification
    await _notify_n8n_hitl(state["conversation_id"], summary, slot)

    # Pause graph execution — resumes when /approve is called
    decision = interrupt({
        "conversation_id": state["conversation_id"],
        "summary": summary,
        "proposed_slot": slot,
    })

    ns = dict(state)
    ns["hitl_summary"] = summary
    ns["hitl_expires_at"] = expires_at
    ns["approval_decision"] = decision

    if decision.get("action") == ApprovalAction.APPROVE:
        ns["status"] = ConversationStatus.CONFIRMED
    else:
        ns["status"] = ConversationStatus.REJECTED

    return ns


async def confirm_node(state: GraphState) -> GraphState:
    from app.services.calc_api import get_calc_client
    slot = state.get("agreed_slot", {})
    guest = state.get("guest_profile", {})
    ns = dict(state)
    try:
        client = get_calc_client()
        booking = await client.book_slot(slot, {"name": guest.get("name"), "email": guest.get("email")})
        ns["status"] = ConversationStatus.CONFIRMED
        ns["messages"] = [{"role": "system", "content": f"Booking confirmed: {booking.get('id')}"}]
        logger.info("Meeting confirmed", conversation_id=state["conversation_id"], booking_id=booking.get("id"))
    except Exception as e:
        ns["status"] = ConversationStatus.FAILED
        ns["error_message"] = f"Booking failed: {e}"
    return ns


async def reject_node(state: GraphState) -> GraphState:
    ns = dict(state)
    ns["status"] = ConversationStatus.REJECTED
    await _send_regret(state, "owner_rejected")
    return ns


async def regret_node(state: GraphState) -> GraphState:
    ns = dict(state)
    ns["status"] = ConversationStatus.REGRET_SENT
    await _send_regret(state, "no_availability")
    return ns


async def failed_node(state: GraphState) -> GraphState:
    ns = dict(state)
    ns["status"] = ConversationStatus.FAILED
    logger.error("Conversation failed", conversation_id=state.get("conversation_id"), error=state.get("error_message"))
    return ns


# ── Routing Functions ──────────────────────────────────────────────────────────

def route_from_supervisor(state: GraphState) -> str:
    status = state.get("status")
    if status == ConversationStatus.FAILED:
        return "failed"
    if status in (ConversationStatus.REGRET_SENT,):
        return "regret"
    if status == ConversationStatus.REJECTED:
        return "reject"
    if status == ConversationStatus.CONFIRMED:
        return "confirm"
    if state.get("should_research"):
        return "research"
    if state.get("should_check_compliance"):
        return "compliance"
    if state.get("should_check_availability"):
        return "scheduling"
    if state.get("should_negotiate"):
        return "negotiation"
    if state.get("should_notify_hitl"):
        return "hitl_notify"
    return "__end__"


def route_after_research(state: GraphState) -> str:
    if state.get("status") == ConversationStatus.FAILED:
        return "failed"
    return "supervisor"


def route_after_compliance(state: GraphState) -> str:
    if state.get("compliance_passed"):
        return "supervisor"
    return "reject"


def route_after_scheduling(state: GraphState) -> str:
    if state.get("status") == ConversationStatus.FAILED:
        return "failed"
    if not state.get("available_slots"):
        return "regret"
    return "supervisor"


def route_after_negotiation(state: GraphState) -> str:
    if state.get("agreed_slot"):
        return "supervisor"
    if state.get("status") == ConversationStatus.REGRET_SENT:
        return "regret"
    return "supervisor"


def route_after_hitl(state: GraphState) -> str:
    decision = state.get("approval_decision", {})
    if decision.get("action") == ApprovalAction.APPROVE:
        return "confirm"
    return "reject"


# ── Helpers ────────────────────────────────────────────────────────────────────

async def _notify_n8n_hitl(conversation_id: str, summary: str, slot: dict) -> None:
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            await client.post(
                f"{settings.N8N_WEBHOOK_URL}/webhook/hitl-notify",
                json={"conversation_id": conversation_id, "summary": summary, "proposed_slot": slot},
                timeout=5.0,
            )
    except Exception as e:
        logger.warning("n8n HITL notification failed (non-fatal)", error=str(e))


async def _send_regret(state: GraphState, reason: str) -> None:
    guest = state.get("guest_profile", {})
    logger.info(
        "Sending regret",
        conversation_id=state.get("conversation_id"),
        guest_email=guest.get("email"),
        reason=reason,
    )
    # TODO: integrate Vapi outbound call or SendGrid email here
