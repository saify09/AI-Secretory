"""
ExecAI — Multi-Agent Executive Personal Assistant
FastAPI Application Entry Point
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from app.utils.logging import configure_logging, logger
from app.api.routes_voice import router as voice_router
from app.api.routes_approval import router as approval_router
from app.api.routes_health import router as health_router
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("ExecAI starting up", environment=settings.ENVIRONMENT)

    # Ensure queue consumer group exists
    from app.services.queue_service import get_queue_service
    queue = get_queue_service()
    await queue.ensure_group()

    logger.info("ExecAI ready")
    yield
    logger.info("ExecAI shutting down")


app = FastAPI(
    title="ExecAI — Executive Personal Assistant",
    description="Multi-Agent AI system for executive meeting management",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.ENVIRONMENT == "development" else ["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(voice_router)
app.include_router(approval_router)
app.include_router(health_router)

# Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.get("/")
async def root():
    return {"service": "ExecAI", "version": "1.0.0", "status": "running"}
