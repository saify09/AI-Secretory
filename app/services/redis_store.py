import json
import redis.asyncio as aioredis
from datetime import datetime
from app.config import settings
from app.utils.logging import logger


class RedisStore:
    def __init__(self):
        self._redis: aioredis.Redis | None = None

    @property
    def redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._redis

    async def ping(self) -> bool:
        return await self.redis.ping()

    # ── State ──────────────────────────────────────────────────────────────

    async def set_state(self, conversation_id: str, state: dict, ttl: int = 604800) -> None:
        """Persist conversation state. TTL = 7 days."""
        if hasattr(state, "model_dump"):
            data = state.model_dump(mode="json")
        else:
            data = state
        await self.redis.setex(
            f"conv:{conversation_id}:data",
            ttl,
            json.dumps(data, default=str),
        )
        status = data.get("status", "UNKNOWN")
        await self.redis.setex(f"conv:{conversation_id}:state", ttl, status)

    async def get_state(self, conversation_id: str) -> dict | None:
        raw = await self.redis.get(f"conv:{conversation_id}:data")
        if raw:
            return json.loads(raw)
        return None

    async def get_status(self, conversation_id: str) -> str | None:
        return await self.redis.get(f"conv:{conversation_id}:state")

    async def delete_state(self, conversation_id: str) -> None:
        await self.redis.delete(
            f"conv:{conversation_id}:data",
            f"conv:{conversation_id}:state",
            f"conv:{conversation_id}:lock",
            f"conv:{conversation_id}:hitl_expires",
        )

    # ── Distributed Lock ───────────────────────────────────────────────────

    async def acquire_lock(self, conversation_id: str, ttl: int = 30) -> bool:
        result = await self.redis.set(
            f"conv:{conversation_id}:lock",
            "1",
            nx=True,
            ex=ttl,
        )
        return result is True

    async def release_lock(self, conversation_id: str) -> None:
        await self.redis.delete(f"conv:{conversation_id}:lock")

    # ── HITL ───────────────────────────────────────────────────────────────

    async def set_hitl_expiry(self, conversation_id: str, expires_at: datetime) -> None:
        await self.redis.set(
            f"conv:{conversation_id}:hitl_expires",
            expires_at.isoformat(),
        )

    async def get_hitl_expiry(self, conversation_id: str) -> str | None:
        return await self.redis.get(f"conv:{conversation_id}:hitl_expires")

    async def scan_expired_hitl(self) -> list[str]:
        """Return conversation_ids where HITL has timed out."""
        now = datetime.utcnow()
        expired = []
        cursor = 0
        while True:
            cursor, keys = await self.redis.scan(cursor, match="conv:*:hitl_expires", count=100)
            for key in keys:
                val = await self.redis.get(key)
                if val:
                    try:
                        expires_at = datetime.fromisoformat(val)
                        if expires_at < now:
                            conv_id = key.split(":")[1]
                            expired.append(conv_id)
                    except ValueError:
                        pass
            if cursor == 0:
                break
        return expired


# Singleton
_store = RedisStore()


def get_redis_store() -> RedisStore:
    return _store
