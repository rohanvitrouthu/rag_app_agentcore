---
title: AgentCore RAG FAQ
emoji: 🔎
colorFrom: blue
colorTo: green
sdk: gradio
app_file: app.py
pinned: false
---

# Lauki FAQ Retrieval Service

This Hugging Face Space hosts the heavy retrieval side of the architecture:

- loads `data/lauki_qna.csv`
- embeds FAQ entries with `sentence-transformers/all-MiniLM-L6-v2`
- indexes vectors with FAISS
- exposes `POST /search` for the AgentCore runtime

Live API:

```text
https://rohanv52-agentcore-rag-faq.hf.space
```

This Space currently provides retrieval API endpoints only. The planned customer-care chatbot UI will call the deployed AgentCore runtime so users see final agent answers, not raw retrieval context.

Run locally:

```bash
cd hf_space
../.venv/bin/uvicorn app:app --host 0.0.0.0 --port 7860
```

Search:

```bash
curl -X POST http://localhost:7860/search \
  -H 'content-type: application/json' \
  -d '{"query":"How do I activate international roaming?","k":3}'
```

Live smoke test:

```bash
curl -X POST https://rohanv52-agentcore-rag-faq.hf.space/search \
  -H 'content-type: application/json' \
  -d '{"query":"How do I activate international roaming?","k":3}'
```
