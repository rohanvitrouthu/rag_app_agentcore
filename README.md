# AgentCore + Hugging Face RAG

This project uses Bedrock AgentCore only for the small agent runtime and moves semantic retrieval to a Hugging Face Space.

Current deployed shape:

- Hugging Face retrieval API: `https://rohanv52-agentcore-rag-faq.hf.space`
- AgentCore runtime: `agentcore_rag_CS` in `ap-south-1`
- Runtime ARN: `arn:aws:bedrock-agentcore:ap-south-1:645804193243:runtime/agentcore_rag_CS-HW2iwm4mSV`
- End-to-end smoke test passed through AgentCore, Groq, and the live Hugging Face retrieval API.
- AgentCore memory is working with `agentcore_CS_memory-J0K53X8K03` after granting the runtime role memory permissions.

There is no chatbot UI yet. The roadmap includes a future customer-care chatbot UI that will call the deployed AgentCore runtime.

## Layout

- `original_spec/` contains the numbered Python scripts from the original YouTube-style project flow.
- `agentcore/faq_agent.py` defines the Groq model and LangChain tools.
- `agentcore/memory.py` wires optional Bedrock AgentCore memory from `AGENTCORE_MEMORY_ID`.
- `hf_space/app.py` loads the FAQ CSV, builds sentence-transformer embeddings, indexes them with FAISS, and serves `POST /search`.
- `AGENTCORE_TROUBLESHOOTING.md` records why the original all-in-AgentCore architecture hit deployment limits.
- `AGENTCORE_MEMORY_TROUBLESHOOTING.md` records the memory errors and fixes from the deployed AgentCore runtime.
- `ROADMAP.md` tracks current progress and the next action items.
- `DEPLOYMENT_CHECKLIST.md` records the deploy and smoke-test commands.

## 1. Configure Environment

Create `.env` from the example if needed:

```bash
cp .env.example .env
```

Set at least:

```text
GROQ_API_KEY=...
GROQ_MODEL=openai/gpt-oss-20b
RETRIEVAL_SERVICE_URL=http://localhost:7860
RETRIEVAL_TIMEOUT_SECONDS=20
AGENTCORE_MEMORY_ID=agentcore_CS_memory-J0K53X8K03
AGENTCORE_MEMORY_REQUIRED=1
```

`AGENTCORE_MEMORY_ID` is only needed when running or deploying with AgentCore memory. Set `AGENTCORE_MEMORY_REQUIRED=1` when deploying memory so a blank memory id fails fast instead of silently disabling memory.

## 2. Run Locally

Use two terminals.

Terminal 1: start the local retrieval API.

```bash
cd hf_space
../.venv/bin/uvicorn app:app --host 0.0.0.0 --port 7860
```

Terminal 2: run the local agent against that retrieval API.

```bash
set -a
source .env
set +a

.venv/bin/python original_spec/00_langgraph_agent.py
```

To ask a different local test question:

```bash
set -a
source .env
set +a

FAQ_TEST_PROMPT="How do I activate international roaming?" \
.venv/bin/python original_spec/00_langgraph_agent.py
```

## 3. Test Retrieval API

To test the deployed Hugging Face retrieval API directly:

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

Expected result: status `200` and relevant FAQ context.

## 4. Run Tests

Run the lightweight project contract tests:

```bash
.venv/bin/python -m unittest discover -s tests
```

## 5. Deploy AgentCore Runtime

Deploy only the lightweight runtime and keep these variables configured:

```text
GROQ_API_KEY
GROQ_MODEL
RETRIEVAL_SERVICE_URL
RETRIEVAL_TIMEOUT_SECONDS
AGENTCORE_MEMORY_ID
```

The AgentCore package should not include FAISS, sentence-transformers, Transformers, or Torch.

Load `.env` first:

```bash
set -a
source .env
set +a
```

Confirm the shell actually has the required values before deploying:

```bash
.venv/bin/python - <<'PY'
import os

required = ["GROQ_API_KEY", "RETRIEVAL_SERVICE_URL"]
if os.getenv("AGENTCORE_MEMORY_REQUIRED", "").strip() in {"1", "true", "yes"}:
    required.append("AGENTCORE_MEMORY_ID")

missing = [name for name in required if not os.getenv(name, "").strip()]
if missing:
    raise SystemExit(f"Missing required env vars: {', '.join(missing)}")

print("Required deploy env vars are set.")
print(f"GROQ_MODEL={os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b')}")
print(f"RETRIEVAL_SERVICE_URL={os.getenv('RETRIEVAL_SERVICE_URL')}")
memory_id = os.getenv("AGENTCORE_MEMORY_ID", "").strip()
print(f"AGENTCORE_MEMORY_ID={memory_id or '<not set>'}")
PY
```

Configure the AgentCore runtime:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore configure \
  --entrypoint ./original_spec/01_agentcore_runtime.py \
  --name agentcore_rag_CS \
  --region ap-south-1 \
  --deployment-type direct_code_deploy \
  --runtime PYTHON_3_13 \
  --requirements-file agentcore/requirements.txt \
  --non-interactive
```

Deploy it:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore deploy \
  --env "GROQ_API_KEY=$GROQ_API_KEY" \
  --env "GROQ_MODEL=${GROQ_MODEL:-openai/gpt-oss-20b}" \
  --env "RETRIEVAL_SERVICE_URL=https://rohanv52-agentcore-rag-faq.hf.space" \
  --env "RETRIEVAL_TIMEOUT_SECONDS=${RETRIEVAL_TIMEOUT_SECONDS:-20}" \
  --env "AGENTCORE_MEMORY_ID=${AGENTCORE_MEMORY_ID}" \
  --env "AGENTCORE_MEMORY_REQUIRED=${AGENTCORE_MEMORY_REQUIRED:-1}" \
  --auto-update-on-conflict
```

If you use a memory created outside the AgentCore toolkit, grant the runtime execution role access to that memory before invoking. The current runtime role is shown in `.bedrock_agentcore.yaml` under `agents.agentcore_rag_CS.aws.execution_role`.

For this project:

```bash
aws iam put-role-policy \
  --role-name AmazonBedrockAgentCoreSDKRuntime-ap-south-1-f0b4ac9dea \
  --policy-name AgentCoreMemoryAccess-agentcore-CS-memory \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Action": [
          "bedrock-agentcore:ListEvents",
          "bedrock-agentcore:CreateEvent",
          "bedrock-agentcore:GetMemoryRecord",
          "bedrock-agentcore:RetrieveMemoryRecords"
        ],
        "Resource": "arn:aws:bedrock-agentcore:ap-south-1:645804193243:memory/agentcore_CS_memory-J0K53X8K03"
      }
    ]
  }'
```

See `DEPLOYMENT_CHECKLIST.md` for Hugging Face Space deployment details and smoke-test notes.

## 6. Invoke AgentCore

Invoke the deployed runtime:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore invoke \
  '{"prompt": "How do I activate international roaming? Answer briefly."}' \
  --agent agentcore_rag_CS
```

If CloudWatch shows `Illegal header value b'Bearer '`, the deployed runtime received an empty `GROQ_API_KEY`. Reload `.env`, run the env check above, then deploy again.

If CloudWatch shows `AGENTCORE_MEMORY_ID is required when memory is enabled`, the deployed runtime received `AGENTCORE_MEMORY_REQUIRED=1` but did not receive `AGENTCORE_MEMORY_ID`. Add the memory id to `.env`, reload `.env`, run the env check above, then deploy again.

If CloudWatch shows `AccessDeniedException` for `bedrock-agentcore:ListEvents`, the runtime execution role does not have access to the configured memory resource. Add the IAM policy above, then invoke again.

Invoke with explicit memory identity:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore invoke \
  '{"prompt": "Remember that I prefer concise answers.", "actor_id": "demo-user", "thread_id": "demo-thread"}' \
  --agent agentcore_rag_CS
```

Use the same `actor_id` and `thread_id` on later calls to continue the same memory thread.

The response should include `"memory_enabled": true`. If it is `false`, the runtime was deployed without a valid `AGENTCORE_MEMORY_ID`.
