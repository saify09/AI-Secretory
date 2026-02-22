from typing import TypedDict, Optional, Annotated
from langgraph.graph.message import add_messages


class GraphState(TypedDict):
    # Identity
    conversation_id: str
    idempotency_key: str

    # Status
    status: str
    error_message: Optional[str]
    retry_count: int

    # Core data
    meeting_request: Optional[dict]
    guest_profile: Optional[dict]
    owner_preferences: Optional[dict]

    # Scheduling
    available_slots: list[dict]
    agreed_slot: Optional[dict]
    negotiation_rounds: list[dict]
    negotiation_complete: bool

    # HITL
    hitl_summary: Optional[str]
    hitl_expires_at: Optional[str]
    approval_decision: Optional[dict]

    # Compliance
    compliance_passed: bool
    compliance_reason: Optional[str]

    # Routing signals
    should_research: bool
    should_check_compliance: bool
    should_check_availability: bool
    should_negotiate: bool
    should_notify_hitl: bool

    # Agent messages
    messages: Annotated[list, add_messages]
