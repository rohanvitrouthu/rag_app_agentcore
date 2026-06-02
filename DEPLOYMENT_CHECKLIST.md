# Deployment Checklist

Use this checklist when deploying the split AgentCore + Hugging Face RAG app.

Latest confirmed deployment:

- Hugging Face API: `https://rohanv52-agentcore-rag-faq.hf.space`
- AgentCore runtime: `agentcore_rag_CS`
- AgentCore region: `ap-south-1`
- AgentCore runtime ARN: `arn:aws:bedrock-agentcore:ap-south-1:645804193243:runtime/agentcore_rag_CS-HW2iwm4mSV`
- Latest Direct Code Deploy package size: `35.51 MB`
- Hugging Face `/health`, Hugging Face `/search`, and AgentCore end-to-end smoke tests passed.
- AgentCore memory is enabled with `agentcore_CS_memory-J0K53X8K03` after adding runtime role memory permissions.

## 1. Confirm Local Inputs

- `.env` has `GROQ_API_KEY`.
- `.env` has `AGENTCORE_MEMORY_ID` and `AGENTCORE_MEMORY_REQUIRED=1` when deploying memory.
- `.env` has `HF_TOKEN` with write access if you need to upload Space changes.
- AWS credentials work in `ap-south-1`.
- `agentcore/requirements.txt` does not include FAISS, sentence-transformers, Torch, or Transformers.

Check AWS identity:

```bash
AWS_REGION=ap-south-1 aws sts get-caller-identity
```

## 2. Deploy Hugging Face Space

Space:

```text
https://huggingface.co/spaces/rohanv52/agentcore-rag-faq
https://rohanv52-agentcore-rag-faq.hf.space
```

Create or reuse the Space:

```bash
set -a
source .env
set +a

.venv/bin/hf repos create rohanv52/agentcore-rag-faq \
  --type space \
  --space-sdk gradio \
  --flavor cpu-basic \
  --public \
  --exist-ok
```

Upload the Space files:

```bash
.venv/bin/hf upload rohanv52/agentcore-rag-faq hf_space . \
  --repo-type space \
  --commit-message "Deploy retrieval service" \
  --exclude "__pycache__/*" \
  --exclude "*.pyc"
```

Note: the current local `HF_TOKEN` can create/read the Space, but Hugging Face rejected uploads with `403 Forbidden: you must use a write token to upload to a repository`.

## 3. Smoke Test Hugging Face API

Health:

```bash
.venv/bin/python - <<'PY'
import httpx

r = httpx.get("https://rohanv52-agentcore-rag-faq.hf.space/health", timeout=20)
print(r.status_code)
print(r.text)
PY
```

Search:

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

Expected result: status `200`, with the international roaming FAQ ranked first.

## 4. Deploy AgentCore Runtime

Configure Direct Code Deploy:

```bash
set -a
source .env
set +a
```

Confirm required env vars are present:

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
memory_id = os.getenv("AGENTCORE_MEMORY_ID", "").strip()
print(f"AGENTCORE_MEMORY_ID={memory_id or '<not set>'}")
PY
```

Configure:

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

Deploy:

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

If using the console-created memory `agentcore_CS_memory-J0K53X8K03`, grant the runtime role access:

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

Expected result: deployment package stays small. The latest successful package was `35.51 MB`.

If CloudWatch shows `AGENTCORE_MEMORY_ID is required when memory is enabled`, the deploy environment was missing `AGENTCORE_MEMORY_ID`. Add it to `.env`, reload `.env`, rerun the env check, and deploy again.

If CloudWatch shows `AccessDeniedException` for `bedrock-agentcore:ListEvents`, the runtime execution role needs the memory IAM policy above.

## 5. Smoke Test AgentCore End-to-End

Invoke the deployed runtime:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore invoke \
  '{"prompt": "How do I activate international roaming? Answer briefly."}' \
  --agent agentcore_rag_CS
```

Expected result: the answer should mention buying a region-specific roaming pack and enabling roaming in device settings.

Smoke test memory continuity:

```bash
AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore invoke \
  '{"prompt":"Tell me about roaming activations.","actor_id":"demo-user","thread_id":"roaming-demo"}' \
  --agent agentcore_rag_CS

AWS_REGION=ap-south-1 AGENTCORE_SUPPRESS_RECOMMENDATION=1 \
.venv/bin/agentcore invoke \
  '{"prompt":"Activate it for Seattle, WA.","actor_id":"demo-user","thread_id":"roaming-demo"}' \
  --agent agentcore_rag_CS
```

Expected result: both responses include `"memory_enabled": true`, and the second response understands that "it" refers to roaming activation.

## 6. Planned Chatbot UI

The project does not currently include a ChatGPT-style customer-care UI.

Planned behavior:

- Show a simple question input and answer area.
- Call the deployed AgentCore runtime.
- Display the final customer-care answer from AgentCore.
- Keep the Hugging Face Space responsible for retrieval only.
