import os
from typing import Any

import httpx
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_groq import ChatGroq


DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required and cannot be empty")
    return value


def _retrieval_url() -> str:
    url = os.getenv("RETRIEVAL_SERVICE_URL", "").strip()
    if not url:
        raise RuntimeError("RETRIEVAL_SERVICE_URL is required")
    return url.rstrip("/")


def _call_retrieval_service(query: str, k: int) -> dict[str, Any]:
    response = httpx.post(
        f"{_retrieval_url()}/search",
        json={"query": query, "k": k},
        timeout=float(os.getenv("RETRIEVAL_TIMEOUT_SECONDS", "20")),
    )
    response.raise_for_status()
    return response.json()


@tool
def search_faq(query: str) -> str:
    """Search the FAQ knowledge base for relevant product, service, or policy entries."""
    data = _call_retrieval_service(query=query, k=3)
    return data.get("context") or "No relevant FAQ entries found."


@tool
def search_detailed_faq(query: str, num_results: int = 5) -> str:
    """Search the FAQ knowledge base with more results for complex questions."""
    k = max(1, min(num_results, 10))
    data = _call_retrieval_service(query=query, k=k)
    return data.get("context") or "No relevant FAQ entries found."


@tool
def reformulate_query(original_query: str, focus_aspect: str) -> str:
    """Search the FAQ knowledge base from a specific aspect of the user's question."""
    query = f"{focus_aspect} related to {original_query}"
    data = _call_retrieval_service(query=query, k=3)
    context = data.get("context")
    if not context:
        return f"No results found for aspect: {focus_aspect}"
    return f"Results for '{focus_aspect}' aspect:\n\n{context}"


SYSTEM_PROMPT = """You are a helpful FAQ assistant with access to a knowledge base.

Your goal is to answer user questions accurately using the available retrieval tools.

Guidelines:
1. Start by using search_faq to find relevant information.
2. If the initial search is not enough, use search_detailed_faq.
3. If the query is complex, use reformulate_query for a specific aspect.
4. Synthesize information from multiple tool calls when useful.
5. Answer clearly and concisely from retrieved information.
6. If retrieval does not find relevant information, say so clearly.
"""


def build_agent(checkpointer: Any | None = None, store: Any | None = None):
    model = ChatGroq(
        model=os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL,
        temperature=0,
        api_key=_required_env("GROQ_API_KEY"),
    )

    agent_kwargs: dict[str, Any] = {}
    if checkpointer is not None:
        agent_kwargs["checkpointer"] = checkpointer
    if store is not None:
        agent_kwargs["store"] = store

    return create_agent(
        model=model,
        tools=[search_faq, search_detailed_faq, reformulate_query],
        system_prompt=SYSTEM_PROMPT,
        **agent_kwargs,
    )
