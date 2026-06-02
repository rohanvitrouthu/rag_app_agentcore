import os
from typing import Any, NamedTuple


class MemoryComponents(NamedTuple):
    checkpointer: Any | None
    store: Any | None
    memory_id: str | None

    @property
    def enabled(self) -> bool:
        return self.checkpointer is not None and self.store is not None


def build_memory_components() -> MemoryComponents:
    """Build AgentCore memory integrations when a memory id is configured."""
    memory_id = (os.getenv("AGENTCORE_MEMORY_ID") or os.getenv("MEMORY_ID") or "").strip()
    if not memory_id:
        required = os.getenv("AGENTCORE_MEMORY_REQUIRED", "").strip().lower()
        if required in {"1", "true", "yes"}:
            raise RuntimeError("AGENTCORE_MEMORY_ID is required when memory is enabled")
        return MemoryComponents(checkpointer=None, store=None, memory_id=None)

    try:
        from langgraph_checkpoint_aws import AgentCoreMemorySaver, AgentCoreMemoryStore
    except ImportError as exc:
        raise RuntimeError(
            "Install langgraph-checkpoint-aws to enable AgentCore memory."
        ) from exc

    return MemoryComponents(
        checkpointer=AgentCoreMemorySaver(memory_id=memory_id),
        store=AgentCoreMemoryStore(memory_id=memory_id),
        memory_id=memory_id,
    )


def invocation_config_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Map runtime payload identity fields into LangGraph configurable keys."""
    actor_id = payload.get("actor_id") or "default-user"
    thread_id = payload.get("thread_id") or payload.get("session_id") or "default-session"

    return {
        "configurable": {
            "actor_id": actor_id,
            "thread_id": thread_id,
        }
    }
