from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # LLM
    OPENAI_API_KEY: str = "sk-placeholder"

    # Vector DB
    PINECONE_API_KEY: str = "placeholder"
    PINECONE_INDEX_NAME: str = "execai-index"
    PINECONE_ENVIRONMENT: str = "us-east1-gcp"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # Postgres
    DATABASE_URL: str = "postgresql+asyncpg://execai:execai_password@localhost:5432/execai"

    # Voice
    VAPI_WEBHOOK_SECRET: str = "placeholder"
    RETELL_WEBHOOK_SECRET: str = "placeholder"

    # Cal.com
    CAL_CLIENT_ID: str = "placeholder"
    CAL_CLIENT_SECRET: str = "placeholder"
    CAL_USERNAME: str = "executive"
    CAL_EVENT_TYPE_ID: int = 1

    # Auth
    JWT_SECRET: str = "change-me-in-production"
    API_KEY_SALT: str = "change-me-salt"

    # n8n
    N8N_WEBHOOK_URL: str = "http://localhost:5678"

    # App
    LOG_LEVEL: str = "info"
    ENVIRONMENT: str = "development"
    OWNER_ID: str = "owner_001"
    HITL_TIMEOUT_HOURS: int = 4

    # Notifications
    SENDGRID_API_KEY: str = "placeholder"
    OWNER_EMAIL: str = "executive@yourcompany.com"
    SLACK_WEBHOOK_URL: Optional[str] = None

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
