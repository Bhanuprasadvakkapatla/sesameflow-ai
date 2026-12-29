# Local runbook
- Health: GET /healthz, GET /readyz. Open /docs for schema.
- Configuration: set DEMO_*_PASSWORD before first DB creation, DATABASE_PATH, MODEL_MODE; no environment secrets in Git.
- For model fallback, verify local Ollama and installed model; switch rules or ml to continue. No hosted provider is configured.
- For stale patch, branch sandbox into a new immutable snapshot and re-run; approve only newest proposal.
- For reset: stop server, export any desired reports, run make reset-demo and confirm; restart and seed. Reset script only touches fixed local demo databases, not arbitrary paths.
- For Docker: copy .env.example to .env, set synthetic demo credentials, docker compose up --build. Data stays on named volume. Never expose demo credentials or port externally.
- The Docker image was built locally. The hosted CI job and external deployment are separate from local verification.

## Monitoring in 0.2.0

Sign in as reviewer or administrator and open **Audit log**. The workspace activity panel covers all sandbox runs. Filtering by run affects the event list only. The audit download contains the current page. The full findings report remains available from the findings view.

- GET /v1/metrics returns workflow and mode groups, nearest-rank latency percentiles, latency buckets, findings, fallback runs, approvals, rejections, applied proposals and HTTP 4xx counts. Approval rate divides approvals by all decisions and is null before any decision. Blocked requests count all API 4xx responses since this worker started, including input errors. Other totals come from retained SQLite data.
- Group latency is the application's internal analysis timer. For full response timing, run `make eval-api`. The two measurements have different boundaries.
- GET /v1/proposals and GET /v1/audit accept limit from 1 to 1,000 and a zero-based offset. X-Total-Count reports all matching records. For a stable multi-page export, pause changes before paging.
- GET /readyz returns 503 for unavailable storage. In local mode, provider_status checks the installed model list with a short timeout and a ten-second cache. A missing model or offline provider allows rules fallback. Use `make verify-ollama` for actual inference.
- Structured API events contain route templates, status and relevant run or proposal IDs. Uvicorn's separate access log may include URLs. Never put secrets in query parameters. Pass --no-access-log to Uvicorn if you only need application events.
- For quality checks, install requirements-dev.txt and run `make quality`. The coverage gate applies to each application module with executable statements. Benchmark failures exit nonzero. Run `make eval` for all seeds and `make eval-api` for the isolated HTTP trial.
