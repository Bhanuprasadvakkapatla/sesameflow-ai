# Threat model

| Threat | Control |
|---|---|
| Model prompt injection | Explicit narrow route schema, only fixed workflow tools, no model mutation interface; local explanation can select only verified finding indices |
| Arbitrary egress | Mode rules by default; local adapter selects trusted configured loopback/ollama host, blocks redirects and proxies |
| Incorrect numeric facts | Exact integer cents / deterministic business metrics; grounded summaries assembled on server |
| Unauthorized changes | Distinct reviewer role; allowlisted fields, approval and row-version checks; audit |
| Duplicate application | Idempotency key and transaction |
| Uploaded sensitive data | Synthetic-only warning, bounded uploads; no external provider |
| Spreadsheet injection | Formula-neutralized CSV cells |
| Browser injection | Render untrusted text through safe text operations; do not evaluate dataset data |
| Secrets | Local demo credentials only, environment overrides; exclude .env and DB from Git |
| Public exposure | Localhost binding, no production claims; public read-only mode is not intended as full public hosting security |

Residual risks: single-host demo, no production identity provider, rate-limit and concurrency constraints, local database administrator can alter records, local model may misroute, no independent penetration test or privacy/security certification. Do not upload real or confidential data or expose default demo credentials on the internet.
