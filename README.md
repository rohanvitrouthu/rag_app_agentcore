# AgentCore + Hugging Face RAG

This project uses Bedrock AgentCore only for the small agent runtime and moves semantic retrieval to a Hugging Face Space.

Current deployed shape:

- Hugging Face retrieval API: `https://rohanv52-agentcore-rag-faq.hf.space`
- AgentCore runtime: `agentcore_rag_CS` in `ap-south-1`
- Runtime ARN: `arn:aws:bedrock-agentcore:ap-south-1:645804193243:runtime/agentcore_rag_CS-HW2iwm4mSV`
- End-to-end smoke test passed through AgentCore, Groq, and the live Hugging Face retrieval API.

There is no chatbot UI yet. The roadmap includes a future customer-care chatbot UI that will call the deployed AgentCore runtime.

## Layout

- `00_langgraph_agent.py` runs the same lightweight LangChain/Groq agent locally.
- `01_agentcore_runtime.py` exposes that agent through `BedrockAgentCoreApp`.
- `agentcore/faq_agent.py` defines the Groq model and LangChain tools.
- `hf_space/app.py` loads the FAQ CSV, builds sentence-transformer embeddings, indexes them with FAISS, and serves `POST /search`.
- `AGENTCORE_TROUBLESHOOTING.md` records why the original all-in-AgentCore architecture hit deployment limits.
- `ROADMAP.md` tracks current progress and the next action items.
- `DEPLOYMENT_CHECKLIST.md` records the deploy and smoke-test commands.

## Local Retrieval Service

```bash
cd hf_space
../.venv/bin/uvicorn app:app --host 0.0.0.0 --port 7860
```

## Live Retrieval API

```bash
.venv/bin/python - <<'PY'
import httpx

r = httpx.post(
    "https://rohanv52-agentcore-rag-faq.hf.space/search",
    json={"query": "How do I activate international roaming?", "k": 3},
    timeout=30,
)
print(r.status_code)
print(r.json()["context"])
PY
```

## Local Agent

```bash
export GROQ_API_KEY=...
export RETRIEVAL_SERVICE_URL=http://localhost:7860
.venv/bin/python 00_langgraph_agent.py
```

## Verification

Run the lightweight project contract tests:

```bash
.venv/bin/python -m unittest discover -s tests
```

## AgentCore Runtime

Deploy only the lightweight root runtime and keep these variables configured:

```text
GROQ_API_KEY
GROQ_MODEL
RETRIEVAL_SERVICE_URL
RETRIEVAL_TIMEOUT_SECONDS
```

The AgentCore package should not include FAISS, sentence-transformers, Transformers, or Torch.

See `DEPLOYMENT_CHECKLIST.md` for the Hugging Face Space and AgentCore deployment steps.

Invoke the deployed runtime:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore invoke \
  '{"prompt": "How do I activate international roaming? Answer briefly."}' \
  --agent agentcore_rag_CS
```
