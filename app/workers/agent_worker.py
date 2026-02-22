"""
Redis Streams consumer that processes conversations through the LangGraph agent.
Run independently: python -m app.workers.agent_worker
"""
import asyncio
import json
import signal
import sys
from app.config import settings
from app.services.queue_service import get_queue_service, CONSUMER_GROUP
from app.services.redis_store import get_redis_store
from app.utils.logging import logger, configure_logging

WORKER_NAME = "worker-01"
RUNNING = True


async def process_message(msg_id: str, data: dict) -> None:
    """Run a single conversation through the agent graph."""
    from app.graph.graph_builder import get_graph
    from langchain_core.runnables import RunnableConfig
    from app.models.enums import ConversationStatus

    conversation_id = data.get("conversation_id")
    if not conversation_id:
        logger.error("Message missing conversation_id", msg_id=msg_id)
        return

    logger.info("Processing conversation", conversation_id=conversation_id, msg_id=msg_id)

    redis = get_redis_store()

    # Acquire distributed lock
    if not await redis.acquire_lock(conversation_id):
        logger.warning("Could not acquire lock — skipping (another worker has it)", conversation_id=conversation_id)
        return

    try:
        # Load state from Redis
        state = await redis.get_state(conversation_id)
        if not state:
            logger.error("State not found for conversation", conversation_id=conversation_id)
            return

        # Build initial GraphState
        graph_state = {
            "conversation_id": conversation_id,
            "idempotency_key": state.get("idempotency_key", conversation_id),
            "status": state.get("status", ConversationStatus.INIT),
            "error_message": state.get("error_message"),
            "retry_count": state.get("retry_count", 0),
            "meeting_request": state.get("meeting_request"),
            "guest_profile": state.get("guest_profile"),
            "owner_preferences": state.get("owner_preferences"),
            "available_slots": state.get("available_slots", []),
            "agreed_slot": state.get("agreed_slot"),
            "negotiation_rounds": state.get("negotiation_rounds", []),
            "negotiation_complete": False,
            "hitl_summary": state.get("hitl_summary"),
            "hitl_expires_at": state.get("hitl_expires_at"),
            "approval_decision": state.get("approval_decision"),
            "compliance_passed": False,
            "compliance_reason": None,
            "should_research": False,
            "should_check_compliance": False,
            "should_check_availability": False,
            "should_negotiate": False,
            "should_notify_hitl": False,
            "messages": [],
        }

        graph = get_graph(settings.REDIS_URL)
        config = RunnableConfig(configurable={"thread_id": conversation_id})

        # Run the graph
        final_state = await graph.ainvoke(graph_state, config)

        # Persist final state back to Redis
        state.update({
            "status": final_state.get("status", state["status"]),
            "guest_profile": final_state.get("guest_profile"),
            "available_slots": final_state.get("available_slots", []),
            "agreed_slot": final_state.get("agreed_slot"),
            "negotiation_rounds": final_state.get("negotiation_rounds", []),
            "hitl_summary": final_state.get("hitl_summary"),
            "hitl_expires_at": final_state.get("hitl_expires_at"),
            "compliance_passed": final_state.get("compliance_passed", False),
            "error_message": final_state.get("error_message"),
            "retry_count": final_state.get("retry_count", 0),
        })
        await redis.set_state(conversation_id, state)

        logger.info(
            "Conversation processed",
            conversation_id=conversation_id,
            final_status=final_state.get("status"),
        )

    except Exception as e:
        logger.error("Agent processing failed", conversation_id=conversation_id, error=str(e))
        # Move to DLQ
        queue = get_queue_service()
        current_state = await redis.get_state(conversation_id) or {}
        retry = current_state.get("retry_count", 0) + 1
        if retry >= 3:
            await queue.move_to_dlq(conversation_id, str(e), retry)
        else:
            # Re-enqueue with incremented retry_count
            current_state["retry_count"] = retry
            await redis.set_state(conversation_id, current_state)
            await queue.enqueue_conversation(conversation_id=conversation_id, retry_count=str(retry))
    finally:
        await redis.release_lock(conversation_id)


async def run_worker():
    configure_logging()
    queue = get_queue_service()
    await queue.ensure_group()
    logger.info("Agent worker started", worker=WORKER_NAME)

    def handle_shutdown(signum, frame):
        global RUNNING
        RUNNING = False
        logger.info("Shutdown signal received")

    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    while RUNNING:
        results = await queue.consume(WORKER_NAME, count=5, block_ms=2000)
        for stream, messages in results:
            for msg_id, data in messages:
                await process_message(msg_id, data)
                await queue.ack(msg_id)

    logger.info("Agent worker stopped")


if __name__ == "__main__":
    asyncio.run(run_worker())
