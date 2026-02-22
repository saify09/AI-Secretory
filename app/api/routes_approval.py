from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from langchain_core.runnables import RunnableConfig
from app.models.schemas import ApprovalRequest, ConversationSummaryResponse
from app.models.enums import ApprovalAction
from app.services.redis_store import RedisStore
from app.utils.security import require_role
from app.utils.idempotency import IdempotencyHandler
from app.dependencies import get_redis, get_idempotency
from app.config import settings
from app.utils.logging import logger

router = APIRouter(prefix="/conversations", tags=["approval"])


@router.post("/{conversation_id}/approve")
async def process_approval(
    conversation_id: str,
    request: ApprovalRequest,
    background_tasks: BackgroundTasks,
    redis: RedisStore = Depends(get_redis),
    idempotency: IdempotencyHandler = Depends(get_idempotency),
    role: str = Depends(require_role("approve")),
):
    # Idempotency
    idem_key = f"approval:{request.idempotency_key}"
    if await idempotency.is_duplicate(idem_key):
        return {"status": "already_processed", "conversation_id": conversation_id}
    await idempotency.mark_processed(idem_key)

    # Validate state
    state = await redis.get_state(conversation_id)
    if not state:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if state.get("status") != "WAITING_FOR_OWNER_APPROVAL":
        raise HTTPException(
            status_code=409,
            detail=f"Not awaiting approval. Current: {state.get('status')}",
        )

    # Check HITL timeout
    hitl_expires = state.get("hitl_expires_at")
    if hitl_expires:
        try:
            if datetime.fromisoformat(hitl_expires) < datetime.utcnow():
                raise HTTPException(status_code=410, detail="Approval window has expired")
        except ValueError:
            pass

    # Resume LangGraph graph
    try:
        from app.graph.graph_builder import get_graph
        graph = get_graph(settings.REDIS_URL)
        config = RunnableConfig(configurable={"thread_id": conversation_id})

        decision = {
            "action": request.action.value,
            "owner_id": request.owner_id,
            "reason": request.reason,
            "decided_at": datetime.utcnow().isoformat(),
        }

        await graph.aupdate_state(config, {"approval_decision": decision}, as_node="hitl_notify")
        await graph.ainvoke(None, config)

    except Exception as e:
        logger.error("Graph resume failed", conversation_id=conversation_id, error=str(e))
        # Fallback: update state directly in Redis
        state["approval_decision"] = decision
        state["status"] = "CONFIRMED" if request.action == ApprovalAction.APPROVE else "REJECTED"
        await redis.set_state(conversation_id, state)

    background_tasks.add_task(_log_approval, conversation_id, request.action.value, request.owner_id, request.reason)

    logger.info("Approval processed", conversation_id=conversation_id, action=request.action.value)
    return {"status": "processed", "conversation_id": conversation_id, "action": request.action.value}


@router.get("/{conversation_id}/summary", response_model=ConversationSummaryResponse)
async def get_summary(
    conversation_id: str,
    redis: RedisStore = Depends(get_redis),
    role: str = Depends(require_role("read")),
):
    state = await redis.get_state(conversation_id)
    if not state:
        raise HTTPException(status_code=404, detail="Conversation not found")

    guest = state.get("guest_profile") or {}
    return ConversationSummaryResponse(
        conversation_id=conversation_id,
        status=state.get("status", "UNKNOWN"),
        guest_name=guest.get("name", "Unknown"),
        guest_company=guest.get("company"),
        priority=guest.get("priority", "medium"),
        rag_summary=guest.get("rag_summary", "No summary available"),
        proposed_slot=state.get("agreed_slot"),
        negotiation_rounds=len(state.get("negotiation_rounds", [])),
        created_at=state.get("created_at", datetime.utcnow()),
    )


@router.get("/{conversation_id}/status")
async def get_status(
    conversation_id: str,
    redis: RedisStore = Depends(get_redis),
):
    status = await redis.get_status(conversation_id)
    if not status:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation_id": conversation_id, "status": status}


@router.post("/internal/hitl/timeout")
async def hitl_timeout(data: dict, redis: RedisStore = Depends(get_redis)):
    """Called internally/by n8n when HITL window expires."""
    conversation_id = data.get("conversation_id")
    state = await redis.get_state(conversation_id)
    if state and state.get("status") == "WAITING_FOR_OWNER_APPROVAL":
        state["status"] = "TIMEOUT"
        state["approval_decision"] = {"action": "reject", "reason": "hitl_timeout"}
        await redis.set_state(conversation_id, state)
    return {"status": "timeout_processed"}


async def _log_approval(conversation_id: str, action: str, owner_id: str, reason: str | None):
    logger.info("Approval audit log", conversation_id=conversation_id, action=action, owner=owner_id, reason=reason)
    # TODO: persist to Postgres audit_log table
