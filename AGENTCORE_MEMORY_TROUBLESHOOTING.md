# AgentCore Memory Troubleshooting Notes

This document records the AgentCore memory errors encountered on June 2, 2026 and how they were resolved.

## Working Outcome

AgentCore memory is now working for the deployed runtime.

The successful shape is:

```text
AgentCore runtime agentcore_rag_CS
  -> LangGraph agent
  -> AgentCoreMemorySaver checkpointing
  -> AgentCore memory agentcore_CS_memory-J0K53X8K03
  -> Groq model
  -> Hugging Face retrieval API
```

Use the same `actor_id` and `thread_id` across invocations to continue the same conversation memory:

```bash
agentcore invoke '{"prompt":"Tell me about roaming activations.","actor_id":"demo-user","thread_id":"roaming-demo"}'

agentcore invoke '{"prompt":"Activate it for Seattle, WA.","actor_id":"demo-user","thread_id":"roaming-demo"}'
```

The runtime response should include:

```json
"memory_enabled": true
```

## 1. Blank Groq API Key

### Symptom

AgentCore returned a runtime `500`. CloudWatch showed:

```text
httpcore.LocalProtocolError: Illegal header value b'Bearer '
```

### Cause

The deployed runtime received an empty `GROQ_API_KEY`. The deploy command expanded this while the shell variable was blank:

```bash
--env "GROQ_API_KEY=$GROQ_API_KEY"
```

### Fix

Load `.env`, verify required variables, and redeploy:

```bash
set -a
source .env
set +a

.venv/bin/python - <<'PY'
import os

required = ["GROQ_API_KEY", "RETRIEVAL_SERVICE_URL"]
missing = [name for name in required if not os.getenv(name, "").strip()]
if missing:
    raise SystemExit(f"Missing required env vars: {', '.join(missing)}")

print("Required deploy env vars are set.")
PY
```

The code now also rejects blank `GROQ_API_KEY` early in `agentcore/faq_agent.py`.

## 2. Memory Silently Disabled

### Symptom

Two invocations used the same returned identity:

```json
"actor_id": "default-user",
"thread_id": "default-session"
```

but the second prompt forgot the first:

```text
Prompt 1: Tell me about roaming activations.
Prompt 2: Activate it for Seattle, WA.
```

The second response did not know what "it" referred to.

### Cause

Returning `actor_id` and `thread_id` did not prove memory was enabled. Before the guard was added, a missing memory id caused the runtime to build the agent without AgentCore memory components.

### Fix

The runtime now returns:

```json
"memory_enabled": true
```

The deployment uses:

```text
AGENTCORE_MEMORY_ID=agentcore_CS_memory-J0K53X8K03
AGENTCORE_MEMORY_REQUIRED=1
```

If `AGENTCORE_MEMORY_REQUIRED=1` is set without a memory id, startup fails instead of silently disabling memory.

## 3. Missing Memory ID At Runtime

### Symptom

CloudWatch showed:

```text
RuntimeError: AGENTCORE_MEMORY_ID is required when memory is enabled
```

### Cause

The deployed runtime had:

```text
AGENTCORE_MEMORY_REQUIRED=1
```

but did not receive:

```text
AGENTCORE_MEMORY_ID
```

### Fix

Set the memory id in `.env`, reload it, and redeploy:

```bash
set -a
source .env
set +a

echo "$AGENTCORE_MEMORY_ID"
```

Expected:

```text
agentcore_CS_memory-J0K53X8K03
```

Then deploy with:

```bash
--env "AGENTCORE_MEMORY_ID=${AGENTCORE_MEMORY_ID}" \
--env "AGENTCORE_MEMORY_REQUIRED=${AGENTCORE_MEMORY_REQUIRED:-1}"
```

## 4. Runtime Role Missing Memory Permissions

### Symptom

CloudWatch showed:

```text
AccessDeniedException when calling the ListEvents operation
not authorized to perform: bedrock-agentcore:ListEvents
```

### Cause

The runtime execution role did not have identity-based permissions for the console-created AgentCore memory:

```text
arn:aws:bedrock-agentcore:ap-south-1:645804193243:memory/agentcore_CS_memory-J0K53X8K03
```

The Hugging Face Space was not involved in this failure. The error happened while `AgentCoreMemorySaver` tried to read checkpoint events before calling Groq or the retrieval API.

### Fix

Attach an inline policy to the runtime execution role:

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

No redeploy is required for this IAM-only fix.

## Current Memory Checklist

Before deploying memory-enabled AgentCore runtime:

- `.env` has non-empty `GROQ_API_KEY`.
- `.env` has `AGENTCORE_MEMORY_ID=agentcore_CS_memory-J0K53X8K03`.
- `.env` has `AGENTCORE_MEMORY_REQUIRED=1`.
- The runtime role has `ListEvents` and `CreateEvent` on the memory ARN.
- Invoke tests reuse the same `actor_id` and `thread_id`.

## Files Updated During The Fix

- `agentcore/memory.py`: optional memory builder, required-memory guard, memory status.
- `agentcore/faq_agent.py`: blank `GROQ_API_KEY` guard.
- `original_spec/01_agentcore_runtime.py`: memory wiring and `memory_enabled` response field.
- `agentcore/requirements.txt`: added `langgraph-checkpoint-aws`.
- `tests/test_project_contracts.py`: added memory/env mapping tests.
- `README.md` and `DEPLOYMENT_CHECKLIST.md`: added env checks, deploy commands, and IAM policy.
