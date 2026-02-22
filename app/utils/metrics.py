from prometheus_client import Counter, Histogram, Gauge

conversations_started = Counter(
    "exec_ai_conversations_started_total",
    "Total conversations started",
    ["channel"],
)

state_transitions = Counter(
    "exec_ai_state_transitions_total",
    "State machine transitions",
    ["from_state", "to_state"],
)

conversations_active = Gauge(
    "exec_ai_conversations_active",
    "Currently active conversations",
)

hitl_pending = Gauge(
    "exec_ai_hitl_pending",
    "Conversations awaiting owner approval",
)

agent_duration = Histogram(
    "exec_ai_agent_duration_seconds",
    "Agent execution time in seconds",
    ["agent_name"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

external_api_calls = Counter(
    "exec_ai_external_api_calls_total",
    "External API calls",
    ["service", "status"],
)

rag_retrieval_duration = Histogram(
    "exec_ai_rag_duration_seconds",
    "RAG pipeline retrieval duration",
)

llm_tokens_used = Counter(
    "exec_ai_llm_tokens_total",
    "LLM tokens consumed",
    ["model", "direction"],
)
