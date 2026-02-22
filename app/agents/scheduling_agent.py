import time
from datetime import datetime, timedelta
from app.graph.state import GraphState
from app.models.enums import ConversationStatus
from app.services.calc_api import get_calc_client
from app.utils.logging import logger
from app.utils.metrics import agent_duration


class SchedulingAgent:
    async def run(self, state: GraphState) -> GraphState:
        t0 = time.time()
        new_state = dict(state)
        conv_id = state.get("conversation_id", "?")

        logger.info("Scheduling agent started", conversation_id=conv_id)

        owner_prefs = state.get("owner_preferences", {})
        duration = state.get("meeting_request", {}).get("requested_duration_minutes", 30)

        # Search next 7 days
        date_from = datetime.utcnow().strftime("%Y-%m-%d")
        date_to = (datetime.utcnow() + timedelta(days=7)).strftime("%Y-%m-%d")

        client = get_calc_client()
        raw_slots = await client.get_availability(date_from, date_to)

        # Filter by owner preferred hours
        pref_start = owner_prefs.get("preferred_hours_start", 9)
        pref_end = owner_prefs.get("preferred_hours_end", 17)
        filtered = []
        for slot in raw_slots:
            try:
                start = datetime.fromisoformat(slot["start"].replace("Z", "+00:00"))
                if pref_start <= start.hour < pref_end:
                    filtered.append({
                        "start": slot["start"],
                        "end": slot.get("end", (start + timedelta(minutes=duration)).isoformat() + "Z"),
                        "timezone": "UTC",
                        "slot_id": f"slot_{start.strftime('%Y%m%d_%H%M')}",
                    })
            except (ValueError, KeyError):
                continue

        new_state["available_slots"] = filtered[:5]  # Top 5 slots
        agent_duration.labels(agent_name="scheduling").observe(time.time() - t0)

        logger.info("Scheduling agent complete", conversation_id=conv_id, slots_found=len(filtered))
        return new_state
