from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID, uuid4
from .enums import ConversationStatus, Channel, Priority, ApprovalAction


class TimeSlot(BaseModel):
    start: datetime
    end: datetime
    timezone: str = "UTC"
    slot_id: str = Field(default_factory=lambda: str(uuid4()))


class GuestProfile(BaseModel):
    guest_id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    email: str
    phone: Optional[str] = None
    company: Optional[str] = None
    title: Optional[str] = None
    linkedin_url: Optional[str] = None
    past_interactions: int = 0
    sentiment_score: float = 0.0
    rag_summary: Optional[str] = None
    priority: Priority = Priority.MEDIUM
    metadata: Dict[str, Any] = Field(default_factory=dict)


class OwnerPreferences(BaseModel):
    owner_id: str
    preferred_hours_start: int = 9
    preferred_hours_end: int = 17
    preferred_timezone: str = "America/New_York"
    min_buffer_minutes: int = 30
    max_daily_external_meetings: int = 3
    blocked_categories: List[str] = Field(default_factory=list)
    auto_reject_unknown: bool = False
    hitl_timeout_hours: int = 4
    preferred_meeting_duration_minutes: int = 30


class MeetingRequest(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    conversation_id: str
    guest_email: str
    guest_name: str
    purpose: str
    requested_duration_minutes: int = 30
    preferred_slots: List[TimeSlot] = Field(default_factory=list)
    raw_transcript: Optional[str] = None
    channel: Channel
    received_at: datetime = Field(default_factory=datetime.utcnow)


class NegotiationRound(BaseModel):
    round_number: int
    proposed_slot: TimeSlot
    guest_response: Optional[str] = None
    accepted: bool = False
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ApprovalDecision(BaseModel):
    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    conversation_id: str
    action: ApprovalAction
    owner_id: str
    reason: Optional[str] = None
    decided_at: datetime = Field(default_factory=datetime.utcnow)
    idempotency_key: str = Field(default_factory=lambda: str(uuid4()))


class ConversationState(BaseModel):
    conversation_id: str = Field(default_factory=lambda: str(uuid4()))
    idempotency_key: str
    status: ConversationStatus = ConversationStatus.INIT
    channel: Channel
    meeting_request: Optional[MeetingRequest] = None
    guest_profile: Optional[GuestProfile] = None
    owner_preferences: Optional[OwnerPreferences] = None
    available_slots: List[TimeSlot] = Field(default_factory=list)
    agreed_slot: Optional[TimeSlot] = None
    negotiation_rounds: List[NegotiationRound] = Field(default_factory=list)
    approval_decision: Optional[ApprovalDecision] = None
    retry_count: int = 0
    max_retries: int = 3
    error_message: Optional[str] = None
    hitl_notified_at: Optional[datetime] = None
    hitl_expires_at: Optional[datetime] = None
    call_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    state_history: List[str] = Field(default_factory=list)

    class Config:
        use_enum_values = True


class AuditLog(BaseModel):
    log_id: str = Field(default_factory=lambda: str(uuid4()))
    conversation_id: str
    event_type: str
    actor: str
    previous_state: Optional[str] = None
    new_state: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── API Request/Response Models ─────────────────────────────────────────

class WebhookVoicePayload(BaseModel):
    call_id: str
    event_type: str
    transcript: Optional[str] = None
    caller_phone: Optional[str] = None
    caller_name: Optional[str] = None
    timestamp: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class WebInboundPayload(BaseModel):
    guest_name: str
    guest_email: str
    purpose: str
    requested_duration_minutes: int = 30
    preferred_timezone: str = "UTC"
    message: Optional[str] = None
    idempotency_key: str = Field(default_factory=lambda: str(uuid4()))


class ApprovalRequest(BaseModel):
    conversation_id: str
    action: ApprovalAction
    owner_id: str
    reason: Optional[str] = None
    idempotency_key: str = Field(default_factory=lambda: str(uuid4()))


class ConversationSummaryResponse(BaseModel):
    conversation_id: str
    status: str
    guest_name: str
    guest_company: Optional[str]
    priority: str
    rag_summary: str
    proposed_slot: Optional[TimeSlot]
    negotiation_rounds: int
    created_at: datetime
