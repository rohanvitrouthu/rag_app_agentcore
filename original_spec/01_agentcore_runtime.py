import sys
from pathlib import Path

from dotenv import load_dotenv
from bedrock_agentcore.runtime import BedrockAgentCoreApp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentcore.faq_agent import build_agent
from agentcore.memory import build_memory_components, invocation_config_from_payload


app = BedrockAgentCoreApp()

_ = load_dotenv()
memory = build_memory_components()
print(f"AgentCore memory enabled: {memory.enabled}")
agent = build_agent(checkpointer=memory.checkpointer, store=memory.store)


@app.entrypoint
def agent_invocation(payload, context):
    """Handler for agent invocation in AgentCore Runtime."""
    print("Received payload:", payload)
    print("Context:", context)

    query = payload.get("prompt", "No prompt found in input.")
    config = invocation_config_from_payload(payload)
    result = agent.invoke({"messages": [("human", query)]}, config=config)

    print("Result:", result)

    configurable = config["configurable"]
    return {
        "result": result["messages"][-1].content,
        "actor_id": configurable["actor_id"],
        "thread_id": configurable["thread_id"],
        "memory_enabled": memory.enabled,
    }


if __name__ == "__main__":
    app.run()
