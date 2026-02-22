import time
from app.graph.state import GraphState
from app.config import settings
from app.utils.logging import logger
from app.utils.metrics import agent_duration


BLOCKED_KEYWORDS = ["sales pitch", "cold outreach", "demo request", "marketing", "advertisement"]


class ComplianceAgent:
    async def run(self, state: GraphState) -> GraphState:
        t0 = time.time()
        new_state = dict(state)
        conv_id = state.get("conversation_id", "?")

        meeting_req = state.get("meeting_request", {})
        guest_profile = state.get("guest_profile", {})
        purpose = meeting_req.get("purpose", "").lower()

        logger.info("Compliance agent started", conversation_id=conv_id)

        # Check blocked categories
        owner_prefs = state.get("owner_preferences", {})
        blocked_cats = owner_prefs.get("blocked_categories", [])

        for keyword in blocked_cats + BLOCKED_KEYWORDS:
            if keyword.lower() in purpose:
                new_state["compliance_passed"] = False
                new_state["compliance_reason"] = f"Request matches blocked category: '{keyword}'"
                agent_duration.labels(agent_name="compliance").observe(time.time() - t0)
                logger.info("Compliance failed", conversation_id=conv_id, reason=new_state["compliance_reason"])
                return new_state

        # Check guest priority
        if guest_profile.get("priority") == "blocked":
            new_state["compliance_passed"] = False
            new_state["compliance_reason"] = "Guest is on blocked list"
            return new_state

        # Auto-reject unknown if configured
        if owner_prefs.get("auto_reject_unknown") and not guest_profile.get("has_history"):
            new_state["compliance_passed"] = False
            new_state["compliance_reason"] = "Unknown guest — auto-reject enabled"
            return new_state

        new_state["compliance_passed"] = True
        new_state["compliance_reason"] = "Passed all compliance checks"
        agent_duration.labels(agent_name="compliance").observe(time.time() - t0)
        logger.info("Compliance passed", conversation_id=conv_id)
        return new_state
