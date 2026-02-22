"""
Cal.com API client with OAuth2.
Falls back to mock slots in development mode.
"""
from datetime import datetime, timedelta
from app.config import settings
from app.utils.logging import logger
from app.utils.retry import with_exponential_backoff


class CalcAPIClient:
    BASE_URL = "https://api.cal.com/v1"

    def __init__(self):
        self._token: str | None = None
        self._token_expires: datetime | None = None

    async def _get_token(self) -> str:
        if self._token and self._token_expires and self._token_expires > datetime.utcnow():
            return self._token
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.BASE_URL}/auth/token",
                    json={
                        "client_id": settings.CAL_CLIENT_ID,
                        "client_secret": settings.CAL_CLIENT_SECRET,
                        "grant_type": "client_credentials",
                    },
                    timeout=10.0,
                )
                data = resp.json()
                self._token = data["access_token"]
                self._token_expires = datetime.utcnow() + timedelta(seconds=data.get("expires_in", 3600) - 60)
                return self._token
        except Exception as e:
            logger.error("Cal.com token fetch failed", error=str(e))
            raise

    @with_exponential_backoff(max_retries=3, base_delay=1.0)
    async def get_availability(self, date_from: str, date_to: str) -> list[dict]:
        if settings.CAL_CLIENT_ID == "placeholder":
            return self._mock_slots()

        import httpx
        token = await self._get_token()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.BASE_URL}/availability",
                headers={"Authorization": f"Bearer {token}"},
                params={"dateFrom": date_from, "dateTo": date_to, "username": settings.CAL_USERNAME},
                timeout=15.0,
            )
            resp.raise_for_status()
            return resp.json().get("slots", [])

    @with_exponential_backoff(max_retries=3, base_delay=1.0)
    async def book_slot(self, slot: dict, guest_info: dict) -> dict:
        if settings.CAL_CLIENT_ID == "placeholder":
            return {"id": "mock-booking-123", "status": "confirmed", **slot}

        import httpx
        token = await self._get_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.BASE_URL}/bookings",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "start": slot.get("start"),
                    "end": slot.get("end"),
                    "attendees": [guest_info],
                    "eventTypeId": settings.CAL_EVENT_TYPE_ID,
                },
                timeout=15.0,
            )
            resp.raise_for_status()
            return resp.json()

    def _mock_slots(self) -> list[dict]:
        """Generate mock slots for development."""
        now = datetime.utcnow()
        slots = []
        for days in [1, 2, 3]:
            base = now + timedelta(days=days)
            for hour in [10, 14]:
                start = base.replace(hour=hour, minute=0, second=0, microsecond=0)
                slots.append({
                    "start": start.isoformat() + "Z",
                    "end": (start + timedelta(minutes=30)).isoformat() + "Z",
                })
        return slots


_client = CalcAPIClient()


def get_calc_client() -> CalcAPIClient:
    return _client
