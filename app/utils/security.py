import hmac
import hashlib
import logging
from fastapi import Security, HTTPException, Depends
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from jose import JWTError, jwt
from app.config import settings

logger = logging.getLogger(__name__)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)

# Role-Based Access Control
ROLES: dict[str, list[str]] = {
    "owner": ["read", "write", "approve", "reject", "cancel"],
    "assistant": ["read", "write"],
    "viewer": ["read"],
    "service": ["write"],
}

# Simple dev API keys (replace with DB lookup in production)
DEV_API_KEYS: dict[str, str] = {
    "dev-owner-key-12345": "owner",
    "dev-service-key-67890": "service",
    "dev-viewer-key-11111": "viewer",
}


def verify_webhook_signature(body: bytes, signature: str, secret: str) -> bool:
    """Verify HMAC-SHA256 webhook signature."""
    if not secret or secret == "placeholder":
        logger.warning("Webhook secret not configured — skipping signature check in dev mode")
        return True
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)


async def validate_api_key(api_key: str) -> str | None:
    """Return role for API key or None if invalid."""
    return DEV_API_KEYS.get(api_key)


def create_access_token(data: dict) -> str:
    return jwt.encode(data, settings.JWT_SECRET, algorithm="HS256")


def require_role(required_permission: str):
    """FastAPI dependency: require a specific permission."""
    async def verifier(
        api_key: str | None = Security(api_key_header),
        token: str | None = Security(oauth2_scheme),
    ) -> str:
        # API key check
        if api_key:
            role = await validate_api_key(api_key)
            if role and required_permission in ROLES.get(role, []):
                return role

        # JWT check
        if token:
            try:
                payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
                role = payload.get("role", "viewer")
                if required_permission in ROLES.get(role, []):
                    return role
            except JWTError:
                pass

        # Dev mode: allow all when no auth configured
        if settings.ENVIRONMENT == "development":
            logger.warning("Auth bypassed in development mode")
            return "owner"

        raise HTTPException(status_code=403, detail="Insufficient permissions")

    return verifier
