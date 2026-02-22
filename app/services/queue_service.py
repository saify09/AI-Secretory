import json
import redis.asyncio as aioredis
from datetime import datetime
from app.config import settings
from app.utils.logging import logger

STREAM_KEY = "exec_ai:conversations"
DLQ_KEY = "exec_ai:dlq"
CONSUMER_GROUP = "exec_ai_workers"


class QueueService:
    def __init__(self):
        self._redis: aioredis.Redis | None = None

    @property
    def redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._redis

    async def ensure_group(self) -> None:
        try:
            await self.redis.xgroup_create(STREAM_KEY, CONSUMER_GROUP, id="0", mkstream=True)
        except Exception:
            pass  # Group already exists

    async def enqueue_conversation(self, conversation_id: str, **kwargs) -> str:
        msg_id = await self.redis.xadd(
            STREAM_KEY,
            {"conversation_id": conversation_id, **{k: str(v) for k, v in kwargs.items()}},
            maxlen=10000,
        )
        logger.info("Conversation enqueued", conversation_id=conversation_id, msg_id=msg_id)
        return msg_id

    async def consume(self, consumer_name: str, count: int = 5, block_ms: int = 1000):
        try:
            results = await self.redis.xreadgroup(
                CONSUMER_GROUP,
                consumer_name,
                {STREAM_KEY: ">"},
                count=count,
                block=block_ms,
            )
            return results or []
        except Exception as e:
            logger.error("Queue consume error", error=str(e))
            return []

    async def ack(self, msg_id: str) -> None:
        await self.redis.xack(STREAM_KEY, CONSUMER_GROUP, msg_id)

    async def move_to_dlq(self, conversation_id: str, error: str, retry_count: int) -> None:
        await self.redis.xadd(
            DLQ_KEY,
            {
                "conversation_id": conversation_id,
                "error": error,
                "retry_count": str(retry_count),
                "failed_at": datetime.utcnow().isoformat(),
            },
        )
        logger.error("Moved to DLQ", conversation_id=conversation_id, error=error)


_queue = QueueService()


def get_queue_service() -> QueueService:
    return _queue
