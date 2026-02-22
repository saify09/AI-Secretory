import time
from datetime import datetime
from app.graph.state import GraphState
from app.models.enums import ConversationStatus
from app.utils.logging import logger
from app.utils.metrics import agent_duration

MAX_ROUNDS = 3


class NegotiationAgent:
    async def run(self, state: GraphState) -> GraphState:
        t0 = time.time()
        new_state = dict(state)
        conv_id = state.get("conversation_id", "?")

        slots = state.get("available_slots", [])
        rounds = list(state.get("negotiation_rounds", []))
        current_round = len(rounds) + 1

        logger.info("Negotiation agent started", conversation_id=conv_id, round=current_round)

        if not slots:
            new_state["negotiation_complete"] = False
            return new_state

        # Pick the next best slot we haven't proposed yet
        proposed_slot_ids = {r.get("proposed_slot", {}).get("slot_id") for r in rounds}
        remaining_slots = [s for s in slots if s.get("slot_id") not in proposed_slot_ids]

        if not remaining_slots:
            # Exhausted all slots
            new_state["negotiation_complete"] = False
            new_state["status"] = ConversationStatus.REGRET_SENT
            return new_state

        proposed_slot = remaining_slots[0]

        # In a real system, this sends TTS via Vapi and waits for guest response.
        # For local dev, we simulate acceptance on round 1.
        simulated_accept = current_round == 1

        round_record = {
            "round_number": current_round,
            "proposed_slot": proposed_slot,
            "guest_response": "accepted" if simulated_accept else "declined",
            "accepted": simulated_accept,
            "timestamp": datetime.utcnow().isoformat(),
        }
        rounds.append(round_record)
        new_state["negotiation_rounds"] = rounds

        if simulated_accept:
            new_state["agreed_slot"] = proposed_slot
            new_state["negotiation_complete"] = True
            new_state["status"] = ConversationStatus.WAITING_FOR_OWNER_APPROVAL
        elif current_round >= MAX_ROUNDS:
            new_state["negotiation_complete"] = False
            new_state["status"] = ConversationStatus.REGRET_SENT
        else:
            new_state["negotiation_complete"] = False
            # Continue negotiating
            new_state["should_negotiate"] = True

        agent_duration.labels(agent_name="negotiation").observe(time.time() - t0)
        logger.info(
            "Negotiation round complete",
            conversation_id=conv_id,
            round=current_round,
            accepted=simulated_accept,
        )
        return new_state
