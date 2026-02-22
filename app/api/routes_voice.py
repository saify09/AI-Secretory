import uuid
from fastapi import APIRouter, Request, HTTPException, Depends, BackgroundTasks
from app.services.redis_store import RedisStore
from app.services.queue_service import QueueService
from app.utils.idempotency import IdempotencyHandler
from app.utils.security import verify_webhook_signature
from app.models.schemas import ConversationState, Channel, WebInboundPayload
from app.config import settings
from app.dependencies import get_redis, get_queue, get_idempotency
from app.utils.logging import logger
from app.utils.metrics import conversations_started

router = APIRouter(prefix="/webhook", tags=["voice"])

NAMESPACE = uuid.UUID("12345678-1234-5678-1234-567812345678")


def call_id_to_conversation_id(call_id: str) -> str:
    """Deterministic UUID5 mapping: call_id → conversation_id."""
    return str(uuid.uuid5(NAMESPACE, call_id))


async def _trigger_agent(
    conversation_id: str,
    transcript: str,
    caller_name: str,
    caller_phone: str,
    purpose: str,
    redis: RedisStore,
    queue: QueueService,
):
    """Initialize state and enqueue for agent processing."""
    from app.models.schemas import MeetingRequest, OwnerPreferences
    from app.models.enums import ConversationStatus

    meeting_req = MeetingRequest(
        conversation_id=conversation_id,
        guest_email=f"caller_{caller_phone.replace('+', '').replace(' ', '')}@voice.call" if caller_phone else "unknown@voice.call",
        guest_name=caller_name or "Unknown Caller",
        purpose=purpose or transcript[:200] if transcript else "Meeting request via phone",
        channel=Channel.VOICE,
        raw_transcript=transcript,
    )

    owner_prefs = OwnerPreferences(owner_id=settings.OWNER_ID)

    state = ConversationState(
        conversation_id=conversation_id,
        idempotency_key=conversation_id,
        channel=Channel.VOICE,
        status=ConversationStatus.INIT,
        meeting_request=meeting_req,
        owner_preferences=owner_prefs,
    )
    await redis.set_state(conversation_id, state)

    await queue.enqueue_conversation(
        conversation_id=conversation_id,
        transcript=transcript or "",
        caller_name=caller_name or "",
        caller_phone=caller_phone or "",
        event="end_of_call",
    )
    conversations_started.labels(channel="voice").inc()


@router.post("/voice/vapi")
async def vapi_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    redis: RedisStore = Depends(get_redis),
    queue: QueueService = Depends(get_queue),
    idempotency: IdempotencyHandler = Depends(get_idempotency),
):
    body = await request.body()
    signature = request.headers.get("X-Vapi-Signature", "")
    if not verify_webhook_signature(body, signature, settings.VAPI_WEBHOOK_SECRET):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    data = await request.json()
    call_id = data.get("call_id", str(uuid.uuid4()))
    event_type = data.get("event_type", "")
    conversation_id = call_id_to_conversation_id(call_id)

    idem_key = f"{call_id}:{event_type}"
    if await idempotency.is_duplicate(idem_key):
        return {"status": "duplicate", "conversation_id": conversation_id}
    await idempotency.mark_processed(idem_key)

    if event_type == "end_of_call":
        background_tasks.add_task(
            _trigger_agent,
            conversation_id=conversation_id,
            transcript=data.get("transcript", ""),
            caller_name=data.get("caller_name", ""),
            caller_phone=data.get("caller_phone", ""),
            purpose="",
            redis=redis,
            queue=queue,
        )

    logger.info("Vapi webhook received", event=event_type, conversation_id=conversation_id)
    return {"status": "accepted", "conversation_id": conversation_id}


@router.post("/voice/retell")
async def retell_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    redis: RedisStore = Depends(get_redis),
    queue: QueueService = Depends(get_queue),
    idempotency: IdempotencyHandler = Depends(get_idempotency),
):
    body = await request.body()
    signature = request.headers.get("X-Retell-Signature", "")
    if not verify_webhook_signature(body, signature, settings.RETELL_WEBHOOK_SECRET):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    data = await request.json()
    call_data = data.get("call", {})
    call_id = call_data.get("call_id", str(uuid.uuid4()))
    event = data.get("event", "")
    conversation_id = call_id_to_conversation_id(call_id)

    idem_key = f"{call_id}:{event}"
    if await idempotency.is_duplicate(idem_key):
        return {"status": "duplicate"}
    await idempotency.mark_processed(idem_key)

    if event == "call_ended":
        background_tasks.add_task(
            _trigger_agent,
            conversation_id=conversation_id,
            transcript=call_data.get("transcript", ""),
            caller_name="",
            caller_phone=call_data.get("from_number", ""),
            purpose=call_data.get("call_analysis", {}).get("call_summary", ""),
            redis=redis,
            queue=queue,
        )

    return {"status": "accepted", "conversation_id": conversation_id}


@router.post("/web")
async def web_inbound(
    payload: WebInboundPayload,
    background_tasks: BackgroundTasks,
    redis: RedisStore = Depends(get_redis),
    queue: QueueService = Depends(get_queue),
    idempotency: IdempotencyHandler = Depends(get_idempotency),
):
    """Web form / API inbound meeting request."""
    if await idempotency.is_duplicate(payload.idempotency_key):
        return {"status": "duplicate"}
    await idempotency.mark_processed(payload.idempotency_key)

    conversation_id = str(uuid.uuid4())

    background_tasks.add_task(
        _trigger_agent,
        conversation_id=conversation_id,
        transcript="",
        caller_name=payload.guest_name,
        caller_phone="",
        purpose=payload.purpose,
        redis=redis,
        queue=queue,
    )

    conversations_started.labels(channel="web").inc()
    logger.info("Web inbound received", conversation_id=conversation_id, guest=payload.guest_email)
    return {"status": "accepted", "conversation_id": conversation_id}
