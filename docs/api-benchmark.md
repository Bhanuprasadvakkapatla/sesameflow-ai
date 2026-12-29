# How long does a complete analysis take?

The NFR-02 target is a 95th percentile below five seconds per analysis on at least 10,000 validated rows per workflow. The [measured report](../reports/api-benchmark.json) includes every elapsed time, machine information, source fingerprints and input hash. Each workflow has a separate pass indicator.

## Reproduce

Run `python -m scripts.benchmark_api` from the repository root with the pinned runtime dependencies installed. The command writes `reports/api-benchmark.json`. It starts a temporary Uvicorn server on an OS-selected loopback port and an isolated SQLite database. It uses random demo passwords, disables proxy inheritance in the client and forces rules-only routing. It requires no Ollama instance, network service or paid API.

## What the measurement includes

The script logs in once as an analyst and sends seven CSV files in a single authenticated upload. The upload measurement includes multipart encoding, parsing, validation, snapshot storage, sandbox creation and response decoding. Data generation, CSV preparation, startup and login are outside both timings.

The analysis timer starts immediately before sending an authenticated `POST /v1/runs` request. It covers local HTTP, session checks, snapshot loading, natural-language routing, deterministic calculations, evidence validation, proposal generation, SQLite persistence, audit recording, response transfer and client-side JSON decoding. Browser rendering, human review and a remote network are outside its scope.

Every request gets a unique idempotency key. Six rounds rotate the starting workflow. There are no discarded warm-up iterations. The script checks the route, mode, evidence verification flag, unique run IDs, stable metric hashes, finding and proposal counts, then confirms the committed run IDs match the audit events. It fails on a request error or inconsistent result. A timing miss is recorded in the report so the sample remains available for diagnosis.

## Dataset and limits

Seed 501 at scale 13 produces 10,400 courses. The upload retains the first 10,000 to stay within the standard per-table limit. All other rows are retained. The upload contains only synthetic input tables. The evaluator's truth labels never enter the service. The API snapshot hash must match the generated input after the course cap.

| Workflow | Validated tables | Rows |
|---|---|---:|
| Sales | Accounts, opportunities, orders | 15,595 |
| Finance | Accounts, invoices, receipts | 17,540 |
| Catalog | Courses and publishers | 10,315 |

The catalog count includes 9,990 validated courses and 325 publishers. Sales and finance share accounts, so summing the three counts would double-count them. All analyses use one immutable snapshot and the same as-of date.

Six sequential samples per workflow yield a nearest-rank p95 equal to the slowest observation. Median latency is the average of the two central observations. Hardware and scheduling will affect reruns. These results describe a single synthetic workload with a shared local server and client process. They establish no concurrency, production reliability or human productivity claim.
