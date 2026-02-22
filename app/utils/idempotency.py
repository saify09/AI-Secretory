import redis.asyncio as aioredis
from app.config import settings


class IdempotencyHandler:
    def __init__(self):
        self._redis: aioredis.Redis | None = None

    @property
    def redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._redis

    async def is_duplicate(self, key: str) -> bool:
        result = await self.redis.get(f"idempotency:{key}")
        return result is not None

    async def mark_processed(self, key: str, ttl: int = 86400) -> None:
        await self.redis.setex(f"idempotency:{key}", ttl, "1")


# Singleton
_handler = IdempotencyHandler()


def get_idempotency_handler() -> IdempotencyHandler:
    return _handler
