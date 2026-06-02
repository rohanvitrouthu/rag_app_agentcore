# Original Spec Scripts

This directory keeps the numbered Python scripts from the original YouTube-style project flow:

- `00_langgraph_agent.py`: local LangChain/Groq agent runner.
- `01_agentcore_runtime.py`: Bedrock AgentCore runtime wrapper for the lightweight agent.
- `02_agentcore_memory.py`: draft memory-enabled AgentCore script.

Treat these as reference scripts. The reusable code for the current project lives in `agentcore/`, and the retrieval service lives in `hf_space/`.
