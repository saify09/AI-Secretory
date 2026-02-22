from app.graph.state import GraphState
from app.models.enums import ConversationStatus
from app.utils.logging import logger


class SupervisorAgent:
    async def run(self, state: GraphState) -> GraphState:
        new_state = dict(state)
        status = state.get("status", ConversationStatus.INIT)
        conv_id = state.get("conversation_id", "?")

        logger.info("Supervisor running", conversation_id=conv_id, status=status)

        # Reset all routing signals
        new_state.update({
            "should_research": False,
            "should_check_compliance": False,
            "should_check_availability": False,
            "should_negotiate": False,
            "should_notify_hitl": False,
        })

        if status == ConversationStatus.INIT:
            new_state["status"] = ConversationStatus.RESEARCHING_GUEST
            new_state["should_research"] = True

        elif status == ConversationStatus.EVALUATING_PRIORITY:
            guest = state.get("guest_profile", {})
            if guest.get("priority") == "blocked":
                new_state["status"] = ConversationStatus.REJECTED
            else:
                new_state["should_check_compliance"] = True

        elif status == ConversationStatus.CHECKING_AVAILABILITY:
            new_state["should_check_availability"] = True

        elif status == ConversationStatus.NEGOTIATING_TIME:
            new_state["should_negotiate"] = True

        elif status == ConversationStatus.WAITING_FOR_OWNER_APPROVAL:
            new_state["should_notify_hitl"] = True

        return new_state
