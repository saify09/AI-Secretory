from fastapi import APIRouter, Depends
from app.services.redis_store import RedisStore
from app.services.vectordb import VectorDBService, get_vectordb_service
from app.dependencies import get_redis

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def liveness():
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness(
    redis: RedisStore = Depends(get_redis),
    vectordb: VectorDBService = Depends(get_vectordb_service),
):
    checks: dict[str, str] = {}

    try:
        await redis.ping()
        checks["redis"] = "ok"
    except Exception as e:
        checks["redis"] = f"error: {e}"

    checks["vectordb"] = "ok" if vectordb.is_ready else "not_configured"

    all_critical_ok = checks.get("redis") == "ok"
    return {
        "status": "ready" if all_critical_ok else "degraded",
        "checks": checks,
    }
