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

## Bedrock AgentCore

AgentCore should deploy only the lightweight runtime:

- `01_agentcore_runtime.py`
- `agentcore/faq_agent.py`
- `agentcore/requirements.txt`

It does not import `sentence-transformers`, FAISS, Torch, Transformers, or local CSV retrieval code. The LangChain tools call `RETRIEVAL_SERVICE_URL/search`.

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
