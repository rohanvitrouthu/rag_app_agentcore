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

## Current Next Item

Resolve Hugging Face upload permissions so future Space updates can be deployed from this machine.

- Replace `HF_TOKEN` with a write token.
- Re-run the Space upload command in `DEPLOYMENT_CHECKLIST.md`.
- Re-run the Hugging Face API smoke test.

## Later

- Add a customer-care chatbot UI that accepts a user question and calls the deployed AgentCore runtime for the final answer.
- Add a tiny scripted smoke test wrapper if repeated deploy checks become common.
- Add CI only after the project is pushed to a remote repository.
