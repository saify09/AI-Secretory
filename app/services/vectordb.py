"""VectorDB service wrapper — health check + namespace management."""
from app.config import settings
from app.utils.logging import logger


class VectorDBService:
    def __init__(self):
        self._index = None
        self._ready = False
        self._setup()

    def _setup(self):
        if settings.PINECONE_API_KEY in ("placeholder", ""):
            logger.warning("VectorDB not configured")
            return
        try:
            import pinecone
            pc = pinecone.Pinecone(api_key=settings.PINECONE_API_KEY)
            self._index = pc.Index(settings.PINECONE_INDEX_NAME)
            self._ready = True
        except Exception as e:
            logger.warning("VectorDB setup failed", error=str(e))

    async def ping(self) -> bool:
        if not self._ready:
            return False
        try:
            self._index.describe_index_stats()
            return True
        except Exception:
            return False

    @property
    def is_ready(self) -> bool:
        return self._ready


_service = VectorDBService()


def get_vectordb_service() -> VectorDBService:
    return _service
