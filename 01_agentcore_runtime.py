from dotenv import load_dotenv
from bedrock_agentcore.runtime import BedrockAgentCoreApp

from agentcore.faq_agent import build_agent


app = BedrockAgentCoreApp()

_ = load_dotenv()
agent = build_agent()


@app.entrypoint
def agent_invocation(payload, context):
    """Handler for agent invocation in AgentCore Runtime."""
    print("Received payload:", payload)
    print("Context:", context)

    query = payload.get("prompt", "No prompt found in input.")
    result = agent.invoke({"messages": [("human", query)]})

    print("Result:", result)

    return {"result": result["messages"][-1].content}


if __name__ == "__main__":
    app.run()
