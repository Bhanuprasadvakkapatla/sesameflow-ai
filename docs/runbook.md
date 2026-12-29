# Local runbook
- Health: GET /healthz, GET /readyz. Open /docs for schema.
- Configuration: set DEMO_*_PASSWORD before first DB creation, DATABASE_PATH, MODEL_MODE; no environment secrets in Git.
- For model fallback, verify local Ollama and installed model; switch rules or ml to continue. No hosted provider is configured.
- For stale patch, branch sandbox into a new immutable snapshot and re-run; approve only newest proposal.
- For reset: stop server, export any desired reports, run make reset-demo and confirm; restart and seed. Reset script only touches fixed local demo databases, not arbitrary paths.
- For Docker: copy .env.example to .env, set synthetic demo credentials, docker compose up --build. Data stays on named volume. Never expose demo credentials or port externally.
- The Docker image was built locally. The hosted CI job and external deployment are separate from local verification.
