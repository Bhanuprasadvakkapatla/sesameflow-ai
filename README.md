# SesameFlow AI

**Independent portfolio prototype — not affiliated with or endorsed by OpenSesame.** All data, organizations, course titles, workflows and policies are fictional. No employer systems, credentials or proprietary records were used. Designed by reference to the public internship guide as a learning project, not as a claim about the company's internal processes.

## Release 0.2.0

[GitHub Actions results](https://github.com/Bhanuprasadvakkapatla/sesameflow-ai/actions/workflows/ci.yml) cover the rules-based pipeline, Docker build and Chromium checks. The Ollama measurements below come from local runs.

The Audit log now shows reviewer and administrator metrics, request failures and latency by workflow. Reviewers can page through large queues. Analysts can sort findings by keyboard and inspect KPI definitions. Local AI requests record their timing, validation and retry results. Unclear requests spanning multiple departments ask for clarification before any tool runs.

All 44 tests passed locally with 93.50% application statement coverage. The full HTTP benchmark completed and audited 18 analyses, with p95 under 1.02 seconds per workflow on this synthetic workload. See [verification and limitations](reports/verification-v0.2.md), [benchmark design](docs/api-benchmark.md) and the [operator runbook](docs/runbook.md).

![Reviewer dashboard with workspace metrics and audit events](reports/screenshots/04-audit.png)

## Problem and solution

Operations analysts spend time reconciling spreadsheets, investigating exceptions and preparing repeatable reports. Generative models can help interpret tasks, but shouldn't invent calculations, merge records or silently change financial transactions. SesameFlow demonstrates a bounded intent planner, deterministic domain tools, source-linked findings and a separate human-controlled sandbox update service.

| Workflow | What it does | Human boundary |
|---|---|---|
| Sales Operations | Open/weighted pipeline, bookings, duplicate candidates, stale opportunities, account/order checks | Reviewer may correct only policy-derived probability |
| Finance | Exact cent-based allocation of referenced receipts, aging, partial/overpayment, duplicate and ambiguous receipts | No finance mutation; acknowledgment only |
| Catalog Intelligence | Metadata checks, same-language duplication candidates, taxonomy-ranked tags and review age | Reviewer may apply allowed taxonomy tags; no auto-merge |

## Quick start (Windows/macOS/Linux)

Python 3.12 recommended. From this folder:

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Interactive API docs: http://127.0.0.1:8000/docs.

Local synthetic demo accounts: analyst / analyst-demo, reviewer / reviewer-demo, admin / admin-demo. These public demonstration credentials **must not** be exposed online. Set environment overrides before first DB initialization. Tokens remain in browser memory; refresh signs out. For local config, copy `.env.example` to `.env` and use `make run` (POSIX shell) or set environment variables manually. With no .env, the DB defaults to `var/sesameflow.sqlite`; example config uses `runtime/sesameflow.sqlite`.

### Demonstrate the complete flow

1. Sign in as analyst. Load seed 42 (or upload synthetic CSV tables following data/seed).
2. Run Sales Operations using "Audit the sales pipeline". Choose the guided selector or natural-language mode.
3. Inspect evidence and a stage/probability proposed change; no source record is changed.
4. Sign in as reviewer. Approve with a reason, then apply the same proposal version. See sandbox row version and audit event.
5. Sign back in as analyst; branch the working copy to a **new immutable snapshot**, then re-run. Compare weighted pipeline and findings.
6. Run finance and catalog; confirm finance has no executable patches. Explore receipt evidence, catalog tags, audit and CSV/JSON download.

### Model modes

- `MODEL_MODE=rules` (default): deterministic bounded intent and grounded template. Works offline.
- `MODEL_MODE=ml`: real learned multinomial Naive Bayes route classifier trained on 30 original synthetic request examples. This is **not a generative LLM**. Use automatic natural-language routing, not an explicit selector, to exercise the classifier. For Linux/macOS: `MODEL_MODE=ml python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. On PowerShell: `$env:MODEL_MODE="ml"` then start as above.
- `MODEL_MODE=local` selects local Ollama for intent routing and evidence ranking. The tested model is `qwen2.5:1.5b`. Business calculations and wording come from verified records. The planner can abstain. A conflicting route or invalid evidence triggers a visible fallback. The model has no mutation tools.

### Reproduce the live experiment

Start Ollama on the same machine as the Python service. If it is not already running, start `ollama serve` in a separate terminal. On macOS or Linux run the following from the activated virtual environment.

```sh
ollama pull qwen2.5:1.5b
python -m scripts.verify_ollama
MODEL_MODE=local MODEL_ID=qwen2.5:1.5b python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The model download is around 1 GB. Weights are excluded from this project. Select **Auto-detect from request** to exercise the planner. Explicit workflow selection skips classification and uses the model for evidence ranking only. The container defaults to rules mode, and the host Ollama service is separate. Container loopback does not refer to the host.

## Architecture

Browser → FastAPI → auth / validated immutable snapshots → bounded planner → one domain tool → evidence/proposals → SQLite review queue. Separate reviewer decision and apply endpoints enforce allowlist, compare-and-swap and idempotency; audit and update commit together. Original input stays immutable, and a new branch snapshot enables re-evaluation.

See [architecture](docs/architecture.md), [threat model](docs/threat-model.md), [data dictionary](docs/data-dictionary.md), [brief](docs/original-brief.md), [creative project](docs/creative-project.md), and [verification report](reports/verification-v0.2.md).

## Local commands and Docker

```bash
make bootstrap  # pinned packages
make seed       # deterministic CSVs and truth metadata
make migrate    # initialize SQLite schema
make run
make test
python -m pip install -r requirements-dev.txt
make quality    # lint, type checks, tests, module coverage gates, evaluation smoke
make eval-api   # loopback HTTP timing across 18 runs
make eval       # five held-out seeds and five stress repetitions
make eval-ai    # opt-in local LLM evaluation (may be slow)
make reset-demo # stop app; type RESET at prompt
cp .env.example .env
docker compose up --build
```

Compose binds localhost on port 8000 with a persistent volume. The Dockerfile was built in an isolated Linux VM using pre-fetched wheels. See [offline builds](wheelhouse/README.md). The Compose configuration and Actions workflow passed local validation. Hosted CI requires authorization and a verified zero-spend limit. The [workflow](.github/workflows/ci.yml) runs on a push to main, a pull request to main or manual dispatch.

## Results and limits

See measured artifacts in reports/. 44 automated tests and two separate Chromium smoke runs passed. See [live inference data](reports/ollama-v0.2.json). Seed 42: 3,075 raw rows; 118 sales findings (12 proposals), 90 finance findings (0 proposals), 93 catalog findings (15 proposals). Counts include structural quarantines. Test results reflect local synthetic fixtures, not employer workloads. Generated anomalies are intentionally aligned with rules, so detection scores are not external validation. ML performance is assessed on small hand-authored prompts. No human time-saving trial, production security certification or real-world accuracy claims. No paid model API calls or hosting charges initiated.

Implementation deviations: single-server HTML/CSS/JS UI instead of Streamlit; Python record processing instead of Pandas/DuckDB; SQLite/Pydantic and explicit orchestration instead of SQLAlchemy/Alembic/LangGraph. Uses stdlib unittest because pytest was unavailable. No automatic merge, external action or general-purpose AI agent. Approximate similarity blocks may miss pairs; scan caps explicitly report truncation. Source input can include sensitive text if misused, so use synthetic records only.

## Public reference context

- [OpenSesame internship guide](https://www.opensesame.com/about/careers/internship-guide#project)
- [About OpenSesame](https://www.opensesame.com/about)
- [AI internship listing](https://job-boards.greenhouse.io/opensesame/jobs/8435502)
- [Future of Work Summit](https://www.opensesame.com/event/future-of-work-summit-2026-the-decisions-that-shape-2027)

These are the source brief's references; not freshly verified during implementation. Recheck current application requirements before submission.

MIT license for original project code. This prototype runs locally. There is no public deployment.
