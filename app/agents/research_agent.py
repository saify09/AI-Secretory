import time
from app.graph.state import GraphState
from app.models.enums import ConversationStatus, Priority
from app.services.rag_pipeline import get_rag_pipeline
from app.utils.logging import logger
from app.utils.metrics import agent_duration


class ResearchAgent:
    async def run(self, state: GraphState) -> GraphState:
        t0 = time.time()
        new_state = dict(state)
        conv_id = state.get("conversation_id", "?")
        meeting_req = state.get("meeting_request", {})

        guest_email = meeting_req.get("guest_email", "unknown@example.com")
        guest_name = meeting_req.get("guest_name", "Unknown")

        logger.info("Research agent started", conversation_id=conv_id, guest=guest_email)

        rag = get_rag_pipeline()
        result = await rag.research_guest(guest_email, guest_name)

        # Determine priority from RAG summary
        summary = result.get("rag_summary", "")
        priority = self._infer_priority(summary)

        guest_profile = {
            "guest_id": f"guest_{guest_email.replace('@', '_').replace('.', '_')}",
            "name": guest_name,
            "email": guest_email,
            "company": meeting_req.get("company"),
            "rag_summary": summary,
            "has_history": result.get("has_history", False),
            "priority": priority,
            "sentiment_score": 0.0,
            "past_interactions": result.get("context_docs", 0),
        }

        new_state["guest_profile"] = guest_profile
        new_state["status"] = ConversationStatus.EVALUATING_PRIORITY

        agent_duration.labels(agent_name="research").observe(time.time() - t0)
        logger.info("Research agent complete", conversation_id=conv_id, priority=priority)
        return new_state

    def _infer_priority(self, summary: str) -> str:
        summary_lower = summary.lower()
        if any(w in summary_lower for w in ["blocked", "spam", "do not meet", "blacklist"]):
            return Priority.BLOCKED
        if any(w in summary_lower for w in ["high priority", "vip", "executive", "ceo", "cto", "investor"]):
            return Priority.HIGH
        if any(w in summary_lower for w in ["low priority", "cold", "unknown", "no history"]):
            return Priority.LOW
        return Priority.MEDIUM
