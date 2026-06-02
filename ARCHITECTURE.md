# Architecture

The project is split into one small agent runtime and one retrieval API.

```text
User
  -> Bedrock AgentCore Runtime
       -> Groq model call
       -> LangChain tools
       -> HTTP call to retrieval service

Hugging Face Space
  -> sentence-transformers
  -> FAISS
  -> CSV loading
  -> /search API
```

Current deployed endpoints:

- Hugging Face Space app: `https://rohanv52-agentcore-rag-faq.hf.space`
- AgentCore runtime name: `agentcore_rag_CS`
- AgentCore region: `ap-south-1`
- AgentCore runtime ARN: `arn:aws:bedrock-agentcore:ap-south-1:645804193243:runtime/agentcore_rag_CS-HW2iwm4mSV`
- AgentCore memory id: `agentcore_CS_memory-J0K53X8K03`

## Bedrock AgentCore

AgentCore should deploy only the lightweight runtime:

- `original_spec/01_agentcore_runtime.py`
- `agentcore/faq_agent.py`
- `agentcore/requirements.txt`

It does not import `sentence-transformers`, FAISS, Torch, Transformers, or local CSV retrieval code. The LangChain tools call `RETRIEVAL_SERVICE_URL/search`.

AgentCore memory is configured by `AGENTCORE_MEMORY_ID`. When that variable is set, the runtime wires `AgentCoreMemorySaver` and `AgentCoreMemoryStore` into the LangChain agent and maps payload `actor_id` plus `thread_id` or `session_id` into the invocation config. The runtime response includes `memory_enabled` so deployment mistakes are visible from invoke output.

The runtime execution role must have AgentCore memory permissions for the configured memory resource. For the current console-created memory, the role needs `bedrock-agentcore:ListEvents`, `bedrock-agentcore:CreateEvent`, `bedrock-agentcore:GetMemoryRecord`, and `bedrock-agentcore:RetrieveMemoryRecords` on:

```text
arn:aws:bedrock-agentcore:ap-south-1:645804193243:memory/agentcore_CS_memory-J0K53X8K03
```

The latest Direct Code Deploy package was `35.51 MB`, which confirms the runtime stayed small after moving retrieval out of AgentCore.

## Hugging Face Space

The Space owns semantic retrieval:

- `hf_space/app.py`
- `hf_space/requirements.txt`
- `hf_space/data/lauki_qna.csv`

Deploy the `hf_space` directory as the Space contents. Set `RETRIEVAL_SERVICE_URL` in AgentCore to the Space URL.

The live Space currently serves API endpoints only:

- `GET /health`
- `POST /search`

There is no chatbot UI yet. A future customer-care chatbot UI should call the deployed AgentCore runtime, not just the retrieval API, so users receive final agent answers rather than raw FAQ context.
