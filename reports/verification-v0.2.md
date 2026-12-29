# SesameFlow AI 0.2.0 verification

**Independent portfolio prototype. No affiliation with or endorsement by OpenSesame.** All inputs and policies are fictional. No public deployment or human productivity study was performed.

## Release checks

| Check | Local observation | Evidence |
|---|---|---|
| Application suite | 44 tests passed in 12.785 seconds on Python 3.12.16 | [Quality log](quality-v0.2.txt) |
| Statement coverage | 93.50% overall. Domain 96.23%, API 91.32%, persistence 98.78%, AI 87.94%, operations 100% | [Per-module gate](../scripts/coverage_gate.py) |
| Static checks | Ruff F and E9, mypy including untyped function bodies in app, Node syntax check and actionlint passed | [CI definition](../.github/workflows/ci.yml) |
| Chromium 158 | Passed in rules and local inference modes, including reviewer paging, audit metrics, keyboard sorting, CSV, mobile layout and sign-out isolation | [Browser log](browser-v0.2.txt) |
| Model integration | Three real HTTP-backed CPU inference scenarios passed with validated evidence | [Model responses and timings](ollama-v0.2.json) |
| Rules evaluation | All 18 workflow and seed combinations passed. Repeated stress results were deterministic | [Benchmark](benchmark.json) |
| HTTP analysis | 18/18 distinct analyses persisted and matched audit events | [API benchmark](api-benchmark.json) |

The [hosted job history](https://github.com/Bhanuprasadvakkapatla/sesameflow-ai/actions/workflows/ci.yml) records the Docker build and containerized dashboard tests by commit. The hosted job uses rules mode. It has no model download or paid inference step. The [earlier verification](verification.md) describes version 0.1.1. Its original evidence is available in [that revision](https://github.com/Bhanuprasadvakkapatla/sesameflow-ai/tree/aeec4b8d090bd323f2f30b8c9d90483e82ff5cf5/reports).

## Full API latency

Authenticated loopback HTTP, rules mode, seed 501. The single upload of 39,575 synthetic rows took 1.978 seconds. Validation excluded 25 rows. Sales and finance share the account table.

| Workflow | Relevant validated rows | Median | p95 |
|---|---:|---:|---:|
| Sales Operations | 15,595 | 467.030 ms | 545.095 ms |
| Finance | 17,540 | 623.830 ms | 704.278 ms |
| Catalog Intelligence | 10,315 | 852.798 ms | 1,012.057 ms |

Six sequential measurements per workflow place the nearest-rank p95 at the slowest sample. The five-second target was met on this machine. Timing includes application validation, persistence, transfer and JSON decoding. Upload, browser rendering and human review were measured separately or excluded. See [methodology](../docs/api-benchmark.md). Generalization to concurrent workloads is untested.

## Model behavior

Qwen2.5 1.5B Q4_K_M through Ollama 0.40.26 selected valid evidence on all three demo requests. Full local test-client runs took 5.52 seconds for Sales, 2.47 for Finance and 2.46 for Catalog. The first includes model startup. Evidence selection alone had a median of 1.843 seconds and a maximum of 2.013 seconds across three calls.

In the subsequent warm routing exercise, policy handled five of 22 prompts without model calls. The model matched 15 of 17 submitted prompts. Two valid JSON replies guessed an unsupported domain for “Hello there” and “Check duplicate records”. Both resulted in a clarification. Guarded outcomes matched 22/22. The rules baseline matched 22/22 and the small learned classifier matched 20/22. No improvement over rules was established. There were no timeouts or malformed replies in the measured sample. Retry behavior is tested using simulated failures.

## Governance and limitations

Concurrent attempts at the same decision and the same application each yielded one success and one conflict. The audit recorded one approval and one application. The recovery test used a disposable database, confirmed cancellation was safe, reset it, rejected the old session and reproduced the seed hash. Advisory acknowledgments now reach runs beyond the previous 1,000-run cutoff.

Generated labels share the generator's assumptions. Perfect rule detection on these seeds cannot establish accuracy on independent business data. Catalog tags come from a controlled glossary. AI selects representative evidence while the server renders exact wording and totals. Only synthetic records belong in this single-host prototype. The current Starlette test client emits an httpx deprecation warning. Browser tests exercise selected paths and viewport sizes, without a formal accessibility audit.
