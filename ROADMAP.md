# Roadmap

## Progress

The architecture pivot is implemented.

- AgentCore now runs only the lightweight agent runtime.
- Semantic retrieval moved to the Hugging Face Space service.
- The AgentCore tool calls the retrieval service over HTTP.
- Heavy retrieval dependencies stay out of the AgentCore package.
- Troubleshooting notes explain why the original all-in-AgentCore deployment failed.
- Lightweight contract tests are in place.
- The Hugging Face retrieval API smoke test passed against the live Space.
- The AgentCore runtime deployed successfully with Direct Code Deploy.
- The AgentCore end-to-end smoke test passed through the live Hugging Face API.
- AgentCore memory is wired into the runtime with `AgentCoreMemorySaver` and `AgentCoreMemoryStore`.
- Memory troubleshooting is complete: blank Groq env, missing memory id, and runtime role memory IAM errors were resolved.
- Memory continuity works when invocations reuse the same `actor_id` and `thread_id`.

## Current Next Item

Run a final documented memory smoke test after any future deploy.

- Invoke once with a stable `actor_id` and `thread_id`.
- Invoke again with a follow-up prompt using the same ids.
- Confirm the response includes `"memory_enabled": true` and remembers the prior turn.

## Follow-Up Item

Resolve Hugging Face upload permissions so future Space updates can be deployed from this machine.

- Replace `HF_TOKEN` with a write token.
- Re-run the Space upload command in `DEPLOYMENT_CHECKLIST.md`.
- Re-run the Hugging Face API smoke test.

## Later

- Add a customer-care chatbot UI that accepts a user question and calls the deployed AgentCore runtime for the final answer.
- Add a tiny scripted smoke test wrapper if repeated deploy checks become common.
- Add CI only after the project is pushed to a remote repository.
