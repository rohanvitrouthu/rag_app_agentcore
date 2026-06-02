import os
import sys
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentcore.faq_agent import build_agent


_ = load_dotenv()


if __name__ == "__main__":
    prompt = os.getenv("FAQ_TEST_PROMPT", "Explain roaming activation.")
    agent = build_agent()
    result = agent.invoke({"messages": [("human", prompt)]})
    print(result["messages"][-1].content)
