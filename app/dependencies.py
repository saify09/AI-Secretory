"""FastAPI dependency injection."""
from app.services.redis_store import get_redis_store, RedisStore
from app.services.queue_service import get_queue_service, QueueService
from app.utils.idempotency import get_idempotency_handler, IdempotencyHandler
from app.services.rag_pipeline import get_rag_pipeline, RAGPipeline
from app.services.calc_api import get_calc_client, CalcAPIClient


def get_redis() -> RedisStore:
    return get_redis_store()


def get_queue() -> QueueService:
    return get_queue_service()


def get_idempotency() -> IdempotencyHandler:
    return get_idempotency_handler()


def get_rag() -> RAGPipeline:
    return get_rag_pipeline()


def get_calc() -> CalcAPIClient:
    return get_calc_client()
