# AgentCore Deployment Troubleshooting Notes

This document records the issues encountered while deploying the FAQ RAG agent to Amazon Bedrock AgentCore, the commands/configuration involved, and the conclusions that led to the planned architecture pivot.

## Project Context

The project started as a local LangChain RAG agent that:

- loads FAQ data from `lauki_qna.csv`
- builds local embeddings with `sentence-transformers/all-MiniLM-L6-v2`
- stores/searches chunks with FAISS
- calls Groq through `langchain-groq`
- exposes the agent through `BedrockAgentCoreApp` in `original_spec/01_agentcore_runtime.py`

The important dependency chain is:

```text
sentence-transformers
  -> transformers
  -> torch
faiss-cpu
scipy
scikit-learn
numpy
```

This dependency chain is the core reason the deployment became too large for AgentCore deployment limits.

## 1. Initial Region Endpoint Failure

### Error

```text
Deploying to Bedrock AgentCore...
Failed to create agent 'agentcore_rag_CS': Could not connect to the endpoint URL:
"https://bedrock-agentcore-control.ap-south-2.amazonaws.com/runtimes/"
Launch failed: Could not connect to the endpoint URL:
"https://bedrock-agentcore-control.ap-south-2.amazonaws.com/runtimes/"
```

### Cause

The generated `.bedrock_agentcore.yaml` used:

```yaml
region: ap-south-2
```

The AgentCore control-plane endpoint was not available for `ap-south-2`. The supported Mumbai region is `ap-south-1`.

### Fix

Reconfigure AgentCore using `ap-south-1`:

```bash
.venv/bin/agentcore configure \
  --entrypoint ./original_spec/01_agentcore_runtime.py \
  --name agentcore_rag_CS \
  --region ap-south-1 \
  --deployment-type container \
  --non-interactive
```

### Result

This moved deployment past the endpoint connectivity failure.

References:

- https://docs.aws.amazon.com/general/latest/gr/bedrock_agentcore.html
- https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html

## 2. ECR Repository Not Configured

### Error

```text
Starting CodeBuild ARM64 deployment for agent 'agentcore_rag_CS' to account ... (ap-south-1)
Generated image tag: ...
Setting up AWS resources (ECR repository, execution roles)...
ECR repository not configured and auto-create not enabled
```

### Cause

The generated container deployment config had:

```yaml
ecr_repository: null
ecr_auto_create: false
```

For container deployment, AgentCore needs an ECR repository to push the built image. The CLI accepts `--ecr auto`, but this is easy to miss because the help text only shows `--ecr TEXT`.

### Fix

Either reconfigure with:

```bash
.venv/bin/agentcore configure \
  --entrypoint ./original_spec/01_agentcore_runtime.py \
  --name agentcore_rag_CS \
  --region ap-south-1 \
  --deployment-type container \
  --ecr auto
```

or set:

```yaml
ecr_repository: null
ecr_auto_create: true
```

### Result

AgentCore created/reused ECR resources and moved to the CodeBuild setup step.

## 3. CodeBuild IAM Trust/Propagation Error

### Error

```text
Launch failed after creating the following resources:
['ECR Repository: ...',
 'Runtime Execution Role: ...',
 'CodeBuild Execution Role: ...'].
Error: An error occurred (InvalidInputException) when calling the CreateProject operation:
CodeBuild is not authorized to perform: sts:AssumeRole on service role.
```

### Cause

The generated CodeBuild role was:

```text
AmazonBedrockAgentCoreSDKCodeBuild-ap-south-1-f0b4ac9dea
```

Inspection showed the trust policy was correct:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "codebuild.amazonaws.com"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "aws:SourceAccount": "645804193243"
        }
      }
    }
  ]
}
```

The likely cause was IAM eventual consistency. The toolkit creates the role and then quickly calls `codebuild:CreateProject`; CodeBuild may not be able to assume the role immediately.

### Fix

Wait 1-2 minutes and rerun:

```bash
.venv/bin/agentcore deploy --env "GROQ_API_KEY=$GROQ_API_KEY"
```

If the issue persists, simplify the CodeBuild role trust policy by removing the `aws:SourceAccount` condition:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "codebuild.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

### Result

Deployment moved past IAM/CodeBuild setup.

## 4. Container Deployment Image Size Limit

### Error

```text
Passing memory configuration to agent: agentcore_rag_CS_mem-
Launch failed: An error occurred (ServiceQuotaExceededException) when calling the
CreateAgentRuntime operation: maxImageSizeMb limit exceeded for account.
Please contact AWS Support for more information.
```

### Cause

The container image exceeded the AgentCore Runtime Docker image quota.

The project installs local embedding and vector-search dependencies:

```text
torch
transformers
sentence-transformers
faiss-cpu
scipy
scikit-learn
numpy
```

Local inspection showed `torch` alone was hundreds of MB in the virtual environment, before accounting for the rest of the stack, base image, caches, and build layers.

### Attempted Mitigation

The generated Dockerfile was temporarily adjusted to:

- disable `uv` package cache
- install with `uv pip install --no-cache`
- delete root/temp caches
- remove a duplicate `COPY . .`
- correct stale `AWS_REGION=ap-south-2` to `ap-south-1`

This was intended to reduce image size without changing application behavior.

### Result

The same image-size error still occurred. Cache cleanup was not enough because the core dependency chain itself was too large.

Reference:

- https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html

## 5. Direct Code Deploy Attempt

### Reason For Trying

Direct Code Deploy avoids Docker/ECR and therefore avoids the container image-size limit. The goal was to see if the agent could fit as a source package instead.

### Correct Reconfigure Command

```bash
.venv/bin/agentcore configure \
  --entrypoint ./original_spec/01_agentcore_runtime.py \
  --name agentcore_rag_CS \
  --region ap-south-1 \
  --deployment-type direct_code_deploy \
  --runtime PYTHON_3_13 \
  --non-interactive
```

For Direct Code Deploy, `--ecr` must not be used. ECR is only for container deployment.

### Error When Mixing Flags

```text
Error: --ecr and --runtime are incompatible.
Use --ecr for container deployment or --runtime for direct_code_deploy deployment.
```

### Package Size Error

```text
Launch failed: Package size (2859.21 MB) exceeds 250MB limit.
Consider reducing dependencies.
```

### Cause

Direct Code Deploy has a much smaller package-size quota than container deployment. The local ML/RAG dependency stack made the source package about 2.8 GB.

### Result

Direct Code Deploy cannot work with the current dependency profile either.

Reference:

- https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html

## 6. Lightweight Retrieval Experiment

During troubleshooting, the code was temporarily modified to replace:

```python
HuggingFaceEmbeddings(...)
FAISS.from_documents(...)
```

with a small in-memory keyword/TF-IDF-style retriever using only Python standard library modules:

```python
csv
re
collections.Counter
math.log
```

The corresponding heavy dependencies were temporarily removed from `pyproject.toml`.

### Goal

Make the AgentCore runtime small enough to deploy by removing:

```text
sentence-transformers
torch
transformers
faiss-cpu
scipy
scikit-learn
```

### Tradeoff

This likely would have solved the package/image-size issue, but it changed retrieval behavior from semantic vector search to lexical keyword search.

### Outcome

The change was reverted because the goal is to preserve the tutorial-style semantic RAG behavior and understand a cleaner architecture.

## 7. Final Conclusion

The deployment failures were not caused by one broken CLI flag. They exposed a mismatch between the current AgentCore deployment quotas and the tutorial project's dependency profile.

Both deployment modes hit hard limits:

```text
Container deployment:
  failed because the Docker image exceeded AgentCore Runtime image limits

Direct Code Deploy:
  failed because the package was 2859.21 MB, above the 250 MB limit
```

The direct cause is the local embedding/vector-search stack:

```text
sentence-transformers + FAISS + PyTorch/Transformers ecosystem
```

## 8. Planned Pivot

Use AgentCore as the agent control plane and move heavy retrieval dependencies out of AgentCore.

Recommended architecture:

```text
User
  -> Bedrock AgentCore Runtime
       -> lightweight LangChain/Groq agent
       -> search_faq tool
       -> HTTP call to retrieval service

Retrieval service
  -> Hugging Face Spaces CPU Basic
  -> sentence-transformers
  -> FAISS
  -> lauki_qna.csv
```

### Why This Fits Better

- AgentCore runtime stays small enough for Direct Code Deploy.
- Hugging Face Spaces CPU Basic can host heavier Python ML dependencies for free-tier experimentation.
- FAISS and `sentence-transformers` behavior can be preserved.
- The system is easier to reason about: AgentCore orchestrates, the retrieval service retrieves.

### Implemented AgentCore Tool Shape

```python
@tool
def search_faq(query: str) -> str:
    response = requests.post(
        os.environ["RETRIEVAL_SERVICE_URL"],
        json={"query": query, "k": 3},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()["context"]
```

### Implemented Retrieval Service Shape

```python
@app.post("/search")
def search(req: SearchRequest):
    results = store.similarity_search(req.query, k=req.k)
    context = "\n\n---\n\n".join(doc.page_content for doc in results)
    return {"context": context}
```

References:

- AgentCore pricing: https://aws.amazon.com/bedrock/agentcore/pricing/
- AgentCore quotas: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html
- Hugging Face Spaces overview: https://huggingface.co/docs/hub/main/spaces-overview

## 9. Implemented Outcome

The planned pivot is now implemented.

Current deployed shape:

```text
User or smoke-test command
  -> Bedrock AgentCore Runtime agentcore_rag_CS
       -> Groq model call
       -> LangChain tools
       -> HTTPS call to Hugging Face retrieval API

Hugging Face Space
  -> sentence-transformers/all-MiniLM-L6-v2
  -> FAISS
  -> data/lauki_qna.csv
  -> /health and /search APIs
```

Confirmed live resources:

- Hugging Face Space repository: `https://huggingface.co/spaces/rohanv52/agentcore-rag-faq`
- Hugging Face API: `https://rohanv52-agentcore-rag-faq.hf.space`
- AgentCore runtime name: `agentcore_rag_CS`
- AgentCore region: `ap-south-1`
- AgentCore runtime ARN: `arn:aws:bedrock-agentcore:ap-south-1:645804193243:runtime/agentcore_rag_CS-HW2iwm4mSV`

Confirmed smoke tests:

- Hugging Face `/health` returned status `200`, 75 documents, and model `sentence-transformers/all-MiniLM-L6-v2`.
- Hugging Face `/search` returned the international roaming FAQ as rank 1.
- AgentCore end-to-end invocation returned the final customer-care answer using the live Hugging Face retrieval API.

The latest Direct Code Deploy package was `35.51 MB`, so the runtime is comfortably below the previous package-size failure.

Remaining deployment caveat:

- The local `HF_TOKEN` can create/read the Space, but uploading Space changes failed with `403 Forbidden: you must use a write token to upload to a repository`.
- Replace `HF_TOKEN` with a write-scoped token before deploying future Space changes from this machine.

Planned UI:

- There is no ChatGPT-style customer-care UI yet.
- The roadmap now includes a future UI with a question input and answer display that calls the deployed AgentCore runtime.

## 10. AgentCore Memory Operational Fixes

AgentCore memory was later added without reintroducing heavy retrieval dependencies into the runtime.

Implemented memory files:

- `agentcore/memory.py`
- `original_spec/01_agentcore_runtime.py`
- `agentcore/requirements.txt`

Memory resource:

```text
agentcore_CS_memory-J0K53X8K03
```

The main issues encountered were operational rather than Hugging Face related:

- Blank `GROQ_API_KEY` caused Groq to receive an invalid `Bearer ` header.
- Missing `AGENTCORE_MEMORY_ID` caused memory to be disabled or, after adding a guard, startup failure.
- The runtime execution role lacked `bedrock-agentcore:ListEvents` on the configured memory resource.

The runtime now returns `memory_enabled` in invoke responses so memory deployment state is visible immediately.

See `AGENTCORE_MEMORY_TROUBLESHOOTING.md` for the detailed error sequence and fixes.
