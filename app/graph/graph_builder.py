"""
Build and compile the ExecAI LangGraph state machine.
"""
from langgraph.graph import StateGraph, END
from app.graph.state import GraphState
from app.graph.transitions import (
    supervisor_node, research_node, compliance_node, scheduling_node,
    negotiation_node, hitl_notify_node, confirm_node, reject_node,
    regret_node, failed_node,
    route_from_supervisor, route_after_research, route_after_compliance,
    route_after_scheduling, route_after_negotiation,
)

_graph = None


def build_graph(redis_url: str | None = None):
    """Build and compile the state graph with optional Redis checkpointer."""
    graph = StateGraph(GraphState)

    # Nodes
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("research", research_node)
    graph.add_node("compliance", compliance_node)
    graph.add_node("scheduling", scheduling_node)
    graph.add_node("negotiation", negotiation_node)
    graph.add_node("hitl_notify", hitl_notify_node)
    graph.add_node("confirm", confirm_node)
    graph.add_node("reject", reject_node)
    graph.add_node("regret", regret_node)
    graph.add_node("failed", failed_node)

    # Entry
    graph.set_entry_point("supervisor")

    # Supervisor conditional routing
    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "research": "research",
            "compliance": "compliance",
            "scheduling": "scheduling",
            "negotiation": "negotiation",
            "hitl_notify": "hitl_notify",
            "confirm": "confirm",
            "reject": "reject",
            "regret": "regret",
            "failed": "failed",
            "__end__": END,
        },
    )

    # Post-node routing
    graph.add_conditional_edges("research", route_after_research, {"supervisor": "supervisor", "failed": "failed"})
    graph.add_conditional_edges("compliance", route_after_compliance, {"supervisor": "supervisor", "reject": "reject"})
    graph.add_conditional_edges(
        "scheduling", route_after_scheduling,
        {"supervisor": "supervisor", "regret": "regret", "failed": "failed"},
    )
    graph.add_conditional_edges(
        "negotiation", route_after_negotiation,
        {"supervisor": "supervisor", "regret": "regret"},
    )

    # Terminal edges
    graph.add_edge("hitl_notify", END)   # Pauses here; resumed externally
    graph.add_edge("confirm", END)
    graph.add_edge("reject", END)
    graph.add_edge("regret", END)
    graph.add_edge("failed", END)

    # Checkpointer
    checkpointer = None
    if redis_url:
        try:
            from langgraph.checkpoint.redis import RedisSaver
            import redis as redis_lib
            r = redis_lib.from_url(redis_url)
            checkpointer = RedisSaver(r)
        except Exception:
            # Fall back to in-memory checkpointer
            from langgraph.checkpoint.memory import MemorySaver
            checkpointer = MemorySaver()
    else:
        from langgraph.checkpoint.memory import MemorySaver
        checkpointer = MemorySaver()

    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=["hitl_notify"],
    )


def get_graph(redis_url: str | None = None):
    global _graph
    if _graph is None:
        _graph = build_graph(redis_url)
    return _graph
