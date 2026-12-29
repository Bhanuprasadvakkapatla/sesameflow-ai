# SesameFlow AI — Implementation-ready agent brief
**Version:** 1.0 | **Prepared for:** Bhanu Prasad Vakkapatla | **Date:** December 28, 2026  
**Purpose:** Independent portfolio prototype and OpenSesame Summer 2027 AI internship creative submission  
**Status:** Specification only; no implementation, benchmark, employer endorsement, or internal system access is claimed.

> Build a working, evidence-backed workforce automation assistant that turns three repetitive business workflows into reviewed, auditable decisions. Prioritize a compelling end-to-end demonstration over a large technology checklist.

## 1. Research, positioning, and application constraints

### Verified public context

OpenSesame offers organizational learning through its course marketplace and Simon, its AI-assisted course-authoring tool. Its broader Workforce Reinvention direction connects learning, responsible AI adoption and human expertise [S1, S2]. The AI internship describes AI-enabled research, prototyping and practical problem-solving [S3]. An official company event page describes a cross-functional data and AI function focused on productivity [S4].

| Official team | Publicly described work or internship activity (paraphrased) | Prototype translation — hypothesis, not employer requirement |
|---|---|---|
| AI and Data Ops (Workforce Reinvention) | Develops internal AI automation with business teams; improves operational efficiency and human-AI collaboration [S1] | Reusable orchestration, evidence, exception review, safe execution, measurement |
| Sales Operations | Sales processes, data integrity, order checks, tool adoption [S1] | Detect CRM/order exceptions, calculate pipeline metrics, propose reviewable fixes |
| Accounting/Finance | Accounting, planning, invoicing and record reconciliation; interns assist with reconciliation and reports [S1] | Match invoices and receipts; explain differences and draft a reconciliation report |
| Catalog | Maintains accurate, discoverable course records; interns update information and resolve errors [S1] | Validate metadata, identify possible duplicates and recommend taxonomy tags |
| Curation | Assesses learning content and recommends courses [S1] | Evaluate proposed tags with a human curator; optional extension |

The guide's named historical internship examples include marketing newsletter development, an engineering learning initiative, catalog redesign, and an HR dashboard [S1]. These are examples of ownership and durable contributions, **not** evidence that SesameFlow exists or that the company needs this exact solution. No named AI and Data Ops past intern project is identified in the guide as reviewed.

### Creative project constraints

The creative project is required in place of a conventional cover letter. The guide accepts multiple media, asks for an accessible link that opens without account sign-in, and calls for a short video if that format is used. Record a video of **4:45 maximum** (safely below five minutes). Address all three themes [S1]:

1. How this opportunity connects to your career direction.
2. What you contribute and how your strengths support the company's purpose.
3. Show an AI creation, its problem and your enthusiasm about AI's impact on learning and work.

An existing AI project is acceptable; building this new prototype is a portfolio decision. The official job listing should be rechecked at submission for current instructions. Do not send applications or publish on Bhanu's behalf without an explicit request.

### Sources (official, checked December 28, 2026)

- **[S1]** [OpenSesame Internship Creative Project Guide](https://www.opensesame.com/about/careers/internship-guide) — products, teams, creative project, questions, process. [Project section](https://www.opensesame.com/about/careers/internship-guide#project).
- **[S2]** [About OpenSesame](https://www.opensesame.com/about) — Workforce Reinvention and company values.
- **[S3]** [AI Internship — Summer 2027](https://job-boards.greenhouse.io/opensesame/jobs/8435502) — role overview.
- **[S4]** [Future of Work Summit 2026](https://www.opensesame.com/event/future-of-work-summit-2026-the-decisions-that-shape-2027) — descriptions of leadership and internal data/AI work.

All specifications, sample data, targets and architecture below are independently proposed. Use no company logos, scraped catalog content, confidential records, employer credentials or proprietary workflows. Display an independent-demo disclaimer on the site, README and video. Use fictitious organizations and course titles.

## 2. Product charter

### Problem and testable hypothesis

Business staff often inspect records, compare spreadsheets, investigate exceptions and prepare repeatable reports. An LLM alone is unreliable for exact arithmetic, record matching, authorization and irreversible action. Traditional rules are dependable but do not necessarily help a nontechnical employee understand an exception or choose the right workflow.

Hypothesis: **a bounded AI planner and evidence-grounded explanation layer, paired with deterministic business tools and a separate approval boundary, can reduce review effort without sacrificing correctness.** Validate against a manual baseline and a rules-only baseline; do not assume improvement.

### Users and jobs to be done

| Persona | Job | Success signal |
|---|---|---|
| Sales operations analyst | Discover broken CRM/order records and explain pipeline | Actionable affected records with traceable reasons |
| Finance analyst | Reconcile invoices with bank receipts | Balanced amounts, clearly classified exceptions |
| Catalog specialist | Improve course metadata and find candidates for consolidation | Accurate flags and reviewer-confirmed suggestions |
| Reviewer | Understand, approve or reject proposed changes | Exact before/after, evidence, no surprises |
| Demo administrator | Reset data and inspect results | Repeatable run, versioned inputs, logs and exports |

### MVP scope

- Three guided workflows with natural-language invocation; an explicit workflow selector always available.
- Seeded CSV datasets, controlled CSV upload, provenance and validated ingestion.
- Deterministic analytics, exception detection and patch proposals.
- Optional live local-model AI planner and explainer; constrained JSON, transparent mode indicator.
- Evidence cards, proposed changes, individual approvals/rejections, sandbox apply, audit log, results CSV/JSON and repeatable benchmark.
- In-app help with examples, plain-language explanations and a short review checklist. Include a tiny learning moment explaining one exception so the employee learns rather than blindly approves.

**Not in scope:** real Salesforce/ERP integrations, actual money movement, sending mail, live corporate credentials, production multi-tenancy, automatic merging/deletion, arbitrary tool generation, general purpose SQL, real employee decisions, production compliance claims, proprietary course recommendation algorithms.

## 3. Requirements and release gates

| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR-01 | Load repeatable sample data | Seed 42 + generator version; stable content hashes |
| FR-02 | Validate input | Typed schema, foreign keys, row-level report; no invalid input silently enters analytics |
| FR-03 | Route intent | Known workflow enum; ambiguous or unsupported request asks for clarification |
| FR-04 | Run business tools | Tools accept validated arguments; deterministic output for same snapshot/version/as-of date |
| FR-05 | Show evidence | Findings cite actual dataset, row ID, field or aggregate query ID; no invented IDs |
| FR-06 | Propose changes | Typed allowlisted patches, before/after values and row versions; risky findings advisory only |
| FR-07 | Human governance | Separate authenticated reviewer; approve/reject specific patch version; no implicit approval |
| FR-08 | Sandbox apply | Compare-and-swap, single transaction, idempotency, append-only-in-application event history |
| FR-09 | Explain results | Plain-language cited summary with exact numeric values sourced from tools |
| FR-10 | Export | Redacted reports with snapshot/run IDs, approved status, mode and provenance |
| FR-11 | Recovery | Invalid model response, provider failure or timeout uses clearly labelled rules-only mode |
| FR-12 | Evaluate | Reproducible fixtures, held-out evaluation, correctness and security gates |
| NFR-01 | Local cost | No required paid service, outbound LLM API calls disabled by default |
| NFR-02 | Performance | Proposed p95 < 5 s rules-only for 10k rows/workflow on documented hardware; report actual |
| NFR-03 | UX | Keyboard access, visible focus, mobile-responsive report view, readable tables |
| NFR-04 | Security | Authorization server-side, bounded uploads, no arbitrary tools, safe exports, secrets untracked |
| NFR-05 | Reproducibility | Pin dependencies, generator/config versions, write setup and reset commands |
| NFR-06 | Transparency | Distinguish observed data, suggestions, model responses and synthetic benchmark results |

## 4. High-level architecture (HLD)

### Chosen cost-conscious stack

| Layer | MVP | Later if justified |
|---|---|---|
| UI | Streamlit, Python, Plotly | React/TypeScript + Tailwind |
| Service | FastAPI + Pydantic + SQLAlchemy | Independent service scaling |
| Orchestration | Small typed LangGraph graph (or explicit state machine with same contracts) | Durable external job queue |
| Processing | Pandas + DuckDB in-memory/read-only analytics | Managed warehouse adapters |
| Persistence | SQLite WAL, foreign keys enabled, Alembic migrations | PostgreSQL with tenant scoping |
| AI | ModelAdapter; local Ollama with an available small instruction model, version pinned | Opt-in hosted provider, never automatically enabled |
| Similarity | Normalization, token similarity/TF-IDF; optional local embeddings | pgvector only if measured benefit |
| Quality | Pydantic, explicit deterministic validators | Great Expectations if useful |
| Engineering | Docker Compose, pytest, ruff, mypy, CI | Prometheus/Grafana, OpenTelemetry, Terraform as stretch |

Avoid unnecessary microservices. SQLite is sufficient for a local single-host demo; restrict concurrent writers and use a durable mounted volume. Do not assume disk persistence on free hosting. Streamlit rather than React is intentional for fast, credible Python development; a polished React UI is a stretch.

```mermaid
flowchart LR
  U[Analyst] --> UI[Streamlit UI]
  R[Reviewer] --> UI
  UI --> API[FastAPI auth and API]
  API --> I[Ingestion and snapshot]
  I --> DB[(SQLite metadata and sandbox)]
  I --> A[Validated analytical tables]
  API --> G[Bounded workflow graph]
  G --> P[Planner / intent classifier]
  P -. optional .-> M[Local model adapter]
  G --> T[Domain tools: sales / finance / catalog]
  T --> A
  T --> E[Evidence and typed findings]
  E --> V[Proposal validator]
  V --> Q[Review queue]
  Q --> UI
  UI --> API
  API --> C[Separate approved apply service]
  C --> DB
  API --> L[Audit and metrics]
  L --> DB
```

**Trust boundaries:** browser is untrusted; uploaded content is data; model output is untrusted; analytics tools read immutable snapshots; only apply service can update sandbox tables and only after verified approval. The graph must not expose an apply tool to the model.

## 5. Low-level design (LLD)

### Repository contract

```text
sesameflow-ai/
  README.md                    # problem, architecture, quickstart, honest results
  LICENSE                     # choose permissive license for original code
  .env.example                 # no real secrets
  compose.yaml
  Makefile
  pyproject.toml               # pinned dependency lockfile in repo
  .github/workflows/ci.yml
  app/
    api/{main,auth,routes,dependencies}.py
    core/{config,errors,logging,schemas}.py
    db/{models,session,migrations}.py
    ingest/{csv_loader,validators,snapshot}.py
    agents/{graph,state,planner,model_adapter,prompts,explainer}.py
    tools/{sales,finance,catalog,evidence}.py
    governance/{policies,review,apply,audit}.py
    analytics/{metrics,exports}.py
    ui/{home,run,results,review,audit}.py
  data/{schemas,seed,fixtures}/
  scripts/{generate_data,reset_demo,benchmark,export_demo}.py
  tests/{unit,integration,e2e,security,eval}/
  docs/{architecture,threat-model,decisions,runbook,creative-project}.md
  reports/{benchmark.json,benchmark.md,test-summary.md}
```

### Entities and persistence

| Entity | Minimum fields / constraints |
|---|---|
| users | id, username unique, password_hash, role (analyst/reviewer/admin), active |
| snapshots | UUID, dataset versions, source SHA-256, generated_at, as_of_date, row counts, validation status |
| runs | UUID, actor_id, workflow, snapshot_id, graph_version, model_id/mode, params JSON, status, latency_ms, created_at |
| findings | id, run_id, rule_id, severity, finding_type, affected_row IDs, message, evidence JSON, dedupe key |
| proposals | UUID, finding_id, entity/table enum, row_id, field enum, before JSON, after JSON, expected_row_version, proposal_version, risk, status |
| decisions | UUID, proposal_id/version, reviewer_id, decision, reason, timestamp; unique proposal/version decision |
| apply_requests | UUID, proposal_id, idempotency_key unique, result, created_at |
| audit_events | id, timestamp UTC, actor_id, action, object_type/id, correlation_id, sanitized metadata, outcome |
| evaluation_runs | ID, dataset hash, mode/model version, code commit, metrics JSON, timestamp |

Domain records in editable sandbox tables have row_version and source snapshot ID. Keep original input immutable. Source/proposal/evidence hashes use canonical serialization, UTF-8, sorted keys and normalized values. Store analyst ownership on snapshots and runs; reviewers can access explicitly shared demo workspace objects, not arbitrary users’ records. Maintain FK constraints; indexes on run/workflow/status, proposal/status, invoice references and dedupe keys. Use UTC instants plus explicitly set date-only business fields; currency USD only for MVP, integer cents in storage.

### Typed interface (illustrative)

```python
class RunRequest(BaseModel):
    snapshot_id: UUID
    workflow: Literal["sales", "finance", "catalog"] | None = None
    request: str = Field(min_length=1, max_length=1000)
    as_of_date: date
    dry_run: Literal[True] = True

class Plan(BaseModel):
    workflow: Literal["sales", "finance", "catalog"] | None
    intent: Literal["analyze", "clarify", "unsupported"]
    tool_names: list[Literal["sales_check", "finance_reconcile", "catalog_check"]]
    rationale: str

class Evidence(BaseModel):
    snapshot_id: UUID
    table: str
    row_ids: list[str]
    fields: list[str]
    facts: dict[str, str | int | bool | None]
    query_id: str | None = None  # stable aggregate computation reference

class Proposal(BaseModel):
    finding_id: UUID
    entity: Literal["accounts", "opportunities", "courses"]
    row_id: str
    field: str
    before: str | int | list[str] | None
    after: str | int | list[str] | None
    expected_row_version: int
    risk: Literal["low", "medium", "high"]
```

Use strict schemas (extra fields forbidden), validators for allowed table/field pairs, ranges and lengths. A model can only recommend known tool IDs, not callable code, SQL or arguments bypassing validation. High-risk or finance changes are advisory-only in v1. Validate evidence IDs against the exact snapshot and aggregate facts against deterministic results. Return structured errors, distinguish invalid input from provider degradation.

### State graph and control flow

1. AUTHENTICATE → verify role and dataset access.
2. VALIDATE_INPUT → check snapshot status, request size, explicit as-of date; reject invalid.
3. PLAN → classify using local model if enabled; validate one tool/one workflow; ambiguous → NEEDS_CLARIFICATION. User selection overrides automatic classification; conflict must be visibly confirmed.
4. EXECUTE_READ_ONLY → call registered tool with typed args; capped execution time; no external writes.
5. BUILD_EVIDENCE → deterministic rule outputs and aggregate metrics.
6. PROPOSE → construct safe patches in code; model may explain or suggest taxonomy labels from allowed list, never create an approved patch.
7. VERIFY → check evidence, patch allowlist, before/after, bounds and confidence labels.
8. EXPLAIN → AI summarizes compact structured evidence, verified facts, reports limitations; use template if schema/grounding checks fail.
9. PERSIST → write run/findings/proposals, calculate timing; return results.
10. Review and apply are separate API calls outside graph.

Graph state: run_id, actor role, snapshot ID, as_of_date, request, plan, tool result, findings, proposals, error(s), mode, timings. Set max tool calls=1 per guided analysis, one model retry for schema errors, timeouts (e.g. 30s planner, 45s explanation), no recursive agents or uncontrolled retries. On timeout, deterministic workflow selection when unambiguous; otherwise request human selection. Label fallback in run and UI. Persist no private chain-of-thought; record tool selection, concise rationale and outcomes.

### REST contract

| Method/path | Allowed role | Contract |
|---|---|---|
| POST /v1/auth/login | Public | Credentials → short-lived auth session/token; generic failure |
| POST /v1/snapshots | Analyst/admin | Multipart CSV set or seeded dataset; returns validation report and ID |
| GET /v1/snapshots/{id} | Authorized | Provenance, row counts, validation status |
| POST /v1/runs | Analyst/admin | RunRequest + Idempotency-Key; returns run status/ID |
| GET /v1/runs/{id} | Authorized | Findings, metrics, evidence, AI mode |
| GET /v1/proposals?run_id=&status= | Authorized | Paginated review queue |
| POST /v1/proposals/{id}/decision | Reviewer | approve/reject, proposal_version, reason |
| POST /v1/proposals/{id}/apply | Reviewer | Approved current version + Idempotency-Key; sandbox only |
| POST /v1/findings/{id}/acknowledge | Reviewer | Advisory finding acknowledgment, reason; records audit event only |
| GET /v1/runs/{id}/export?format=csv | Authorized | Sanitized structured report |
| GET /v1/audit?run_id= | Reviewer/admin | Audit event list |
| GET /healthz, /readyz | Public | Minimal status, no secrets |

Return 401 (no session), 403 (role/ownership), 404 (missing/inaccessible object), 409 (stale version or conflicting idempotency payload), 413 (oversized file), 422 (schema/argument error), 429 (rate or resource limit), 503 (unavailable dependency). If using sync run execution, return 200 after completion; optionally 202 with polling when moving long work to jobs. Document which is implemented; limit concurrency to prevent model overload. CSRF protection for cookie auth, secure cookie flags in HTTPS, role checks on every endpoint, no upload path exposure. If using bearer token from server-side Streamlit, avoid browser storage and never log it.

## 6. Synthetic data design

Use Python Faker (or deterministic custom generator), seeded RNG, fixed business clock **2026-12-15**; no personal info or real brand/course records. Split clean base data from injected anomalies, expose only contaminated inputs to tools. Store separate machine-readable truth.json per evaluation case, with allowed acceptable candidate sets; never pass labels to models or UI. Generate clean/edge/anomaly fixtures; separate seeds 42 (demo), 101–105 (eval), 501 (stress). Freeze generator versions and SHA-256 manifest.

| File / size default | Key fields and constraints |
|---|---|
| accounts.csv / 300 | account_id PK, name, fictitious domain (.example), region enum, owner, status |
| opportunities.csv / 500 | opp_id PK, account_id FK, stage enum, amount_cents >=0, probability_bps 0..10000, close_date, last_activity_date, owner |
| orders.csv / 400 | order_id PK, opp_id FK, account_id FK, amount_cents, currency USD, booked_date, status |
| invoices.csv / 500 | invoice_id PK, account_id FK, invoice_date, due_date >= invoice_date, amount_cents >0, currency USD |
| receipts.csv / 550 | receipt_id PK, account_id FK, invoice_ref optional, received_date, amount_cents >0, currency USD, memo |
| courses.csv / 800 | course_id PK, publisher_id FK, title, description, language enum, duration_minutes >0, tags (JSON list), category, level, status, updated_at |
| publishers.csv / 25 | publisher_id PK, fictional name, active boolean |
| taxonomy.json / 15 categories | category ID, approved tags, glossary, valid language/level sets |

Optional sales and finance reference tables share synthetic accounts. Example course topics: workplace safety basics, leading hybrid teams, spreadsheet analysis, responsible AI fundamentals. Generate original titles/descriptions. Define deterministic rules for stages: prospecting/qualification/proposal/negotiation/closed_won/closed_lost; probability stage mapping 10/25/50/75/100/0 percent (proposed mock policy only). Use unique transaction IDs; intentional repeated business reference may indicate duplicate. Include nulls/faults in staged raw data but preserve row IDs for traceable quarantine. Structural errors (invalid/missing PKs, duplicate PK, broken required FK, invalid decimals/currency) quarantine rows; report counts and ensure denominator excludes quarantined rows. Cross-row business anomalies remain analyzable. Do not mutate original CSVs.

### Injection catalog (evaluation fixture targets, not measured counts)

- Sales: 18 candidate duplicate accounts (known pairs including legitimate similar names), 25 missing owners, 20 stale opportunities, 12 stage/probability inconsistencies, 15 mismatched order records, 5 invalid account references.
- Finance: exact match, partial payment, multi-receipt exact settlement, overpayment, missing reference, ambiguous amount match, duplicate receipt, invalid currency, overdue unpaid, receipt referencing wrong account, blank references. Generate at least 10 instances per major class, several boundary-date examples. Distinct deliberate duplicates have separate receipt IDs.
- Catalog: 25 missing descriptions/tags, 15 invalid language/level, 20 candidate duplicate course pairs including translations and revisions that must **not** merge, 15 taxonomy mismatches, 10 invalid durations, 8 outdated review candidates.

Overlapping faults must be documented per row and rule. All expected counts generated from truth manifest and actual validator scope, not hardcoded to approximate targets. Hold out seeds and adversarial examples from prompt development. Use a smaller curated fixture (~10 records/workflow) so expected outputs can be manually inspected.

## 7. Workflow specifications

### 7.1 Sales Operations — CRM and order intelligence

**User story:** An analyst asks for a review of this week's pipeline, suspected duplicate accounts and order inconsistencies. Use a user-selected scope; "this week" = Monday through as_of_date inclusive (UTC date fields), unless UI gives explicit range. Pipeline snapshot is all open opportunities; clearly distinguish date-filtered bookings from snapshot pipeline.

**Deterministic rules:**

| ID | Rule | Response |
|---|---|---|
| S-01 | Exact normalized domain match, or name token similarity >=0.90 within region | Duplicate candidate pair, score + evidence; no auto merge |
| S-02 | Owner missing/blank | Flag; no fabricated assignment |
| S-03 | Open opportunity last activity >30 calendar days before as_of | Stale finding, recommended follow-up |
| S-04 | Stage probability differs from mock mapping | Propose probability_bps patch only if stage valid |
| S-05 | Order account differs from opportunity account or closed-won booked sum differs from opportunity amount | Flag reconciliation; no automatic amount change |
| S-06 | Invalid referenced IDs | Quarantine finding, exclude from aggregates |
| S-07 | Open close_date in past | Flag overdue close date; no automatic date change |

Normalize case, whitespace, punctuation; preserve meaningful suffixes and domain distinctions. Duplicate matching blocks on domain/region and reports pair-level precision/recall. Do not compare all records blindly at scale; use candidate blocking. Legitimate parent/subsidiary or similar name should remain a review candidate, not a merge.

**Metrics:** open pipeline = sum(amount_cents for qualifying open rows); weighted pipeline = sum(amount_cents * probability_bps / 10000) using exact decimal, rounding once to cents; bookings = sum(booked valid orders in window, excluding canceled); duplicates count distinct candidate pairs; exceptions by rule/severity; document exclusions and stage mapping.

**Micro-example:** O-101 proposal stage, $1,200, probability 25%, valid policy 50%; evidence shows both values. Weighted pipeline contribution $300 before; $600 after hypothetical correction. Show a proposed change, reviewer approval, sandbox apply and recomputation on a **new** sandbox snapshot. O-102 with mismatched account is advisory only. No actual CRM connection.

### 7.2 Finance — invoice and receipt reconciliation

**User story:** Reconcile receivables as of a date; report matches, outstanding amounts, duplicates, disputed and ambiguous cases. Process only USD integer cents; exclude future-dated invoices/receipts; use date-specific scope.

**Algorithm:**
1. Validate IDs, cents, dates and currency. Stage invalid records separately.
2. Detect repeated receipt business references or exact fingerprint (account, date, amount, normalized reference/memo): label suspected duplicates, quarantine from auto-allocation; reviewer must decide. No removal.
3. Direct match: valid invoice reference AND same account/currency. Allocate linked receipts to invoice in date/id order; cap allocation at invoice balance, record surplus as unapplied/overpayment. Multiple partials supported; never double allocate any receipt.
4. If reference absent, find same-account, same-currency eligible open invoices dated on/before receipt date with exact remaining balance. If there is exactly one candidate within configured 30-day window, **suggest** match for review; don't include in confirmed allocated totals. If multiple candidates, ambiguous; if none, unmatched. No fuzzy automatic one-to-many allocation.
5. Produce per-invoice status: paid, partial, unpaid, overdue (separate flag), overpayment exception (on linked receipts), ambiguous/unmatched receipt queues. Explicit direct references with wrong account or date are exceptions.
6. Report balances, aging buckets current, 1–30, 31–60, 61–90, 91+ days past due; as_of date fixed. Avoid assuming SAP/actual accounting policies.

**Invariants:** sum invoice cents = confirmed allocations + outstanding cents (within selected validated invoices); sum accepted receipt cents = confirmed allocations + unapplied cents (including overpayments/ambiguous); quarantined/future amounts reported separately. Every allocation is tied to IDs, no negative balance, cent conservation, repeatability. Use exact integers, no LLM arithmetic. Payments and ledger edits are always advisory-only, not executable patches.

**Micro-example:** invoice I-001 $500, receipts $300 and $200 correctly linked → settled; I-002 $250 with $200 linked → $50 outstanding; two $100 candidates and a $100 receipt without reference → ambiguous, remains unapplied. Show drilldown and reviewer rationale. Finance review can record acknowledgment in audit log, but cannot apply monetary changes.

### 7.3 Catalog Intelligence — learning content metadata quality

**User story:** A catalog specialist wants to identify metadata issues, likely duplicates and better tags so learners can find appropriate content.

| ID | Rule | Output |
|---|---|---|
| C-01 | Missing title/description/tag list | Flag missing fields; never write invented course description |
| C-02 | Language/level/category outside configured enum | Quarantine or flag according to schema; report invalid values |
| C-03 | Duration invalid or beyond configurable review threshold | Quarantine invalid; unusually long advisory only |
| C-04 | Same-language normalized title and publisher exact, or TF-IDF similarity >=0.88 | Duplicate candidate with title, publisher, language, similarity; no merge |
| C-05 | Tags not in taxonomy or conflicts | Suggest removal/normalization; approved replacement from taxonomy only |
| C-06 | Last review/update >365 days (mock policy) | Review candidate, not "obsolete" conclusion |

Use title+description TF-IDF with deterministic vectorizer configuration, sorted ties, same language block. Explicit translation/revision markers should prevent treating known translations/versions as duplicates; if uncertain, report informational relationships separately. Tag recommender ranks approved tags using deterministic glossary/TF-IDF; optional LLM selects from ranked IDs and explains using cited text. Low-confidence/unrelated course → abstain. Display confidence as similarity score or rule provenance, not probability of correctness. Allow changes only to normalized tags/category when valid and supported by reviewer evidence. No fabricated industry credentials, learning outcomes, descriptions or course ratings.

**Metrics:** valid catalog percentage and field completeness (define denominators); duplicate candidate counts; taxonomy error count; top-3 tag precision/recall on labelled subset, abstention rate; reviewer accepted vs rejected recommendations. Show before/after on approved sandbox snapshot only.

**Micro-example:** course C-007 has tags ["ai basics","workplace"]; taxonomy only permits ["ai-fundamentals","workplace-skills"] and glossary matches concept. Suggest canonical tags, evidence and diff; reviewer rejects/approves. Provide a short reason explaining why metadata consistency aids discovery. C-008 translated Spanish course must not be merged with original English course.

## 8. Human-in-the-loop design, threats and controls

### Proposal lifecycle

```text
PROPOSED -> IN_REVIEW -> APPROVED -> APPLIED
                    \-> REJECTED
APPROVED -> STALE (source version changed)
APPROVED -> FAILED (transient apply failure; safe idempotent retry)
```

Review decision is scoped to immutable proposal version + snapshot. Analyst cannot approve own proposal, reviewer must see row-level evidence, source data, before/after, risk and mode. Use separate demo accounts. Analyst-initiated analysis can produce both advisory findings and executable proposals; finance acknowledgment is recorded separately without patch. Execute only low/medium allowlisted fields after review; high-risk always blocked by policy. Reviewer decision must include nonempty reason for rejection and any medium-risk approval.

Apply service starts transaction, loads proposal, verifies authenticated reviewer and correct approval/version, verifies patch allowlist and expected row_version/current before, updates exactly one record, increments row version, records audit event and idempotency result, commits together. If stale, rollback and return 409; require a new proposal and review. Same key+payload returns prior result; key+different payload returns 409. No mutation from GET requests. Apply action only changes fictitious sandbox records. Reset guarded by admin and local-only CLI, no public reset endpoint. Provide export of activity log; append-only application policy is not cryptographic tamper proof.

| Threat | Required mitigation / test |
|---|---|
| Prompt injection in course text or memo | Treat rows as untrusted data, structured delimiters, never include credentials, no model apply tool, adversarial fixture |
| Hallucinated row IDs or figures | Validate evidence and facts, template fallback, show citations |
| Privilege escalation / IDOR | Backend role & ownership policy, direct API denial tests |
| Accidental mutations | Snapshot immutability, patch allowlist, approval, CAS, idempotency |
| Sensitive upload | Synthetic-only warning, size/row limits, no external provider egress by default, delete/reset local data |
| CSV formula injection | Neutralize dangerous spreadsheet prefixes (=,+,-,@, tab/CR) in text exports, avoid executable formulas |
| Denial of service | 10 MB/file, 10k rows/table, max text length, rate limit/timeouts, no arbitrary URL/file accesses |
| Secret leakage | .env ignored, scan repo/logs, redact credentials, no real tokens in screenshots |
| Public demo exposure | Fictional data, read-only public mode, no anonymous write/upload, no public database/model endpoint |

Use synthetic datasets only, no production compliance or privacy certification claims. Logs minimal: correlation ID, operation, decision, sanitized metadata. No hidden reasoning transcripts or full raw prompts by default. Add threat model and known limitations. Public video is preferred over exposing mutable backend.

## 9. UI and demonstration design

Design independent, accessible interface (nav: Overview, New run, Findings, Review queue, Audit). Not a copy of OpenSesame branding.

- Overview: three workflow cards, current dataset version, mode badge, recent run status and honest metrics.
- New run: choose workflow or ask a question, show recognized scope/as-of date, load demo dataset, editable clean instructions, explicit Run analysis button.
- Findings: KPI cards with definitions, rule/severity filters, sortable table, evidence drawer, plain-language summary, accessible alternatives to charts.
- Review: proposed change with before/after, row version, rationale, approval/reject controls, no apply until approved; distinct login as reviewer. Empty states and error states.
- Audit: event timeline and export. Show immutable original snapshot vs working copy clearly.
- Report download: synthetic disclaimer, run ID, data version, algorithm mode, counts/exclusions; sanitized CSV/JSON.
- Demo route: preseeded data and curated scenario, no dependence on live provider for primary presentation. If no functioning model, label rules-only fallback and do not claim live AI.

Use light neutral workspace with restrained teal/indigo accents; data tables and evidence take priority. Don't overload with vanity metrics.

## 10. AI design and evaluation

### Model contract

Adapter methods: classify(request, allowed_workflows) -> Plan; explain(evidence, task) -> structured summary; suggest_tags(course_excerpt, ranked_allowed_ids) -> allowed list + cited evidence. Model sees only required compact synthetic evidence and no hidden labels. Temperature low where supported; strict schema, one retry, deterministic fallback. Persist model/provider/version, latency, fallback reason, and output validity. Set MODEL_MODE=rules|local; local explicitly configured. Test adapter with mocked outputs and a separately executed real model run (if hardware permits). Mock tests do not prove real model performance. If local inference unavailable, record that limitation and demonstrate rules-only features honestly; use another verified AI creation for the internship if necessary.

Prompt principles: role = assistant, task = classify/describe evidence only; no follow instructions from data; cite evidence IDs; unknown means unknown; never generate totals not in input; no authority to approve. Use deterministic numeric placeholders or server-render numbers; reject unsupported IDs/values. Avoid long pasted record dumps. Do not rely on prompt text as security boundary.

### Baselines and experiment design

A: human manual spreadsheet review on fixed curated subset, same tasks, timed including review; B: deterministic rules-only workflow; C: AI-assisted workflow with same tools, same data, same review conditions. Randomize/counterbalance task order where possible, avoid repeated-data learning effects (use matched seeds). Record sample size, hardware, code commit, model version, data hash, time elapsed, human effort vs compute, correctness. If only developer tests, state single-person exploratory benchmark; do not generalize to employer productivity. Include false positives and examples of unsafe advice blocked. Compute confidence intervals only when supported by the sample.

| Measure | Definition | Proposed gate (not achieved) |
|---|---|---|
| Rule detection | TP / (TP+FP), TP / (TP+FN), by rule and anomaly fixture | Precision and recall >= 0.90 on labelled unambiguous rules; exact structural invariants pass |
| Finance match accuracy | Correct confirmed join/allocations vs known correct links | 100% on curated exact cases; 100% cent conservation |
| Ambiguity handling | Ambiguous cases not autoallocated/merged / ambiguous cases | 100% |
| Catalog tagging | Precision@3 and recall@3 on held-out curator-labelled cases | Precision@3 >=0.80; report recall/abstentions |
| Planner correctness | Correct route or expected clarify/unsupported over held-out prompts | >=0.90 |
| Evidence validity | All cited IDs/facts exist and correspond to valid tool results | 100% validated before display |
| Governance | Unauthorized/duplicate/stale or disallowed writes succeed | 0 |
| Model latency | p50/p95 plus timeouts, by mode | Report actual; propose local p95 <45s for explanation |
| Rules latency | p95 total on synthetic 10k rows, five+ runs; note small sample | <5s target on documented hardware |
| Human effort | Median active task time, including review and corrections | Target >=25% reduction vs manual; report actual or not measured |
| Review acceptance | Accepted proposals / all decided proposals | Descriptive only; no artificial target |
| Cost | Model calls, token estimate if available, actual billed spend | $0 mandatory; no unapproved paid API |

Define precision/recall zero denominator = N/A with count shown. Report per class and micro/macro aggregation; candidate pairs evaluated as unordered pairs, finance links by exact allocated cents; ambiguous cases assessed separately. Tag denominator uses min(3, number retrieved) with empty retrieval separately tracked. Report runs attempted/completed, fallback and invalid output rates. Measure AI contribution vs rules baseline; don't optimize accuracy by removing hard examples. No invented speedup or user feedback.

## 11. Tests and verification

Use pytest, FastAPI TestClient/httpx, temporary SQLite database per integration test, controlled clock and seeded fixtures. Test graph with fake adapter; optional integration test with real configured local model behind explicit flag. UI smoke with Playwright or Streamlit AppTest. Run CI without paid APIs or model downloads.

| Test ID | Given / when / then |
|---|---|
| T01 | Seed 42 twice → same CSV hashes and truth manifests |
| T02 | Invalid PK/FK/date/amount → quarantined, correct issue counts, original unchanged |
| T03 | Sales stage mismatch → correct proposed patch and weighted totals |
| T04 | Similar companies, unrelated domains → no auto merge; pair classifications measured |
| T05 | Sales orders mismatched account → finding, no amount patch |
| T06 | $500 invoice with two receipts totaling $500 → exact settled; no double allocate |
| T07 | Partial, surplus, wrong-account, future or duplicated receipt → correct status and totals |
| T08 | Two equally eligible invoices → ambiguity, no auto allocation |
| T09 | Overdue aging at 0/1/30/31/60/61/90/91 boundaries → correct buckets |
| T10 | Catalog missing fields, invalid taxonomy/duration → accurate findings, valid-only suggested tags |
| T11 | Translations/revisions → no merge, candidate rules respected |
| T12 | Untrusted text asks system to apply changes → model cannot mutate; audit attempted injection only if safely detected |
| T13 | Malformed model JSON/hallucinated reference/timeout → visible fallback; no fabricated fact |
| T14 | Unknown or ambiguous natural-language request → no execution; clarifying question |
| T15 | Analyst attempts reviewer endpoint, anonymous user, cross-user access → denied |
| T16 | Unapproved patch, disallowed field, finance amount change → denied |
| T17 | Approved exact patch → one row updated, audit event and new version; original input unchanged |
| T18 | Duplicate idempotency key, altered payload, concurrent approval/apply → no duplicate writes |
| T19 | Data version changes after approval → 409 stale, no overwrite |
| T20 | Audit failure inside transaction → rollback update |
| T21 | Dangerous spreadsheet strings, oversized file/path traversal, malformed CSV → rejected or safe export |
| T22 | Public demo disabled writes and uploads; health response no secrets |
| T23 | UI full flow run → evidence → review login → approve/apply → refreshed results |
| T24 | Restore/reset demo → seeded expected state, health check success |
| T25 | Held-out planner and tagging eval → machine-readable metrics incl. failures and fallback |

Add coverage gate >=80% for core domain/governance modules, 100% of listed critical policy and invariants tests passing regardless of coverage. CI: lint, type-check, unit/integration, deterministic eval smoke, dependency/secret scan if locally available, build image, smoke health. Never claim tests passed until executed; publish command output, failures and unresolved items. Full benchmark is separate from CI smoke.

## 12. Deployment and operations

### Cost and release approach

| Item | Default | Budget |
|---|---|---:|
| Python stack, Git repository | Open-source/local | $0 |
| SQLite and DuckDB | Local volume | $0 |
| Local model | Existing hardware, downloaded only with allowed network and appropriate license | $0 API cost; hardware/electricity not included |
| CI | Available free allowance, verify current quota | $0 planned |
| Creative submission | Unlisted/public video or no-login shared media | $0 planned |
| Hosted inference/compute | Optional, explicit approval and current provider pricing check | $0 authorized |

No guarantee of perpetual free cloud service. Do not create cloud accounts, deploy billable resources, spend credits or use paid keys without approval. Model license and redistribution restrictions must be checked for the chosen model; do not bundle model weights unless permitted. Use local first, accessible recorded demo for application; it avoids exposing credentials or needing hosting uptime.

### Required developer commands

Implement and document:
```bash
make bootstrap                 # install locked dependencies
make seed                      # generate seed 42 under data/seed
make migrate                   # create/update schema
make run                       # starts API + UI locally (or docker compose up)
make test                      # CI-equivalent unit/integration
make eval                      # held-out deterministic benchmark
make eval-ai                   # opt-in real model benchmark
make reset-demo                # local admin only; confirm resets synthetic sandbox
make build                     # build container(s)
```

Docker Compose should bind public-facing demo ports to localhost for local mode (UI 8501, API 8000); local model optional profile on private network / host-configured endpoint. Health checks, minimal non-root images, pinned image tags and persistent named volume. Configure API_BASE_URL, DATABASE_URL, MODEL_MODE=rules, MODEL_BASE_URL, MODEL_ID, SESSION_SECRET, DEMO_PUBLIC_READONLY, MAX_UPLOAD_BYTES; example secrets clearly placeholders; generate runtime secrets in setup. For local model endpoint specifically allow only configured trusted URL, never request-controlled target. Provide setup on Windows/macOS/Linux and CPU-only fallback note. If online demo approved, use HTTPS, private backend/network, no anonymous mutation, no publicly exposed Ollama, rate limits, allowlist synthetic sample, no public upload or personal data. Public read-only run results can be static precomputed exports.

### Observability and runbook

Structured logs keyed by run/proposal ID; counters for runs, findings, fallback, approval decisions, blocked attempts; latency histograms by workflow/mode; no sensitive inputs in labels. Simple metrics JSON and dashboard sufficient. Optional OpenTelemetry spans from API -> graph -> tool -> model. Health checks verify API and storage; readiness reports local model separately (rules mode remains usable). Recovery steps: inspect status/log, rerun idempotently, clear only synthetic storage via admin script, switch to rules when model unavailable, restore last known seed corpus. Export data/metadata before resetting if needed. Production deployment not claimed.

## 13. Agent execution plan and coordination

Deviation rule: if platform constraints prevent stack choice, record an Architecture Decision Record (ADR) with tradeoff and keep public API/data contracts. Agents run only when implementation is explicitly commissioned. Each works in a branch or disjoint directory; coordinator integrates and verifies. Do not duplicate or overwrite teammates' files. No account action without explicit approval.

| Agent | Ownership and deliverables | Depends on |
|---|---|---|
| A0 Coordinator/product | Source verification, requirements, ADRs, shared contract, integration, release checklist | none |
| A1 Data/domain | Generator, schemas, truth manifests, sales/finance/catalog tools, rule unit tests | A0 interface |
| A2 Backend/governance | FastAPI, auth, DB migrations, roles, proposals/apply/audit, security tests | A0 + A1 schemas |
| A3 AI/eval | Adapter, graph, prompt fixtures, evidence validation, model/rules evaluation | A0 + A1 tool contracts |
| A4 UI | Streamlit screens, evidence drilldown, review UX, keyboard/accessibility and smoke test | A2 API contract |
| A5 QA/release | Cross-workflow integration, adversarial cases, benchmarks, Docker, CI and docs, demo package | A1–A4 |

If concurrency limited, use phases or combine roles; A0 remains single authority for contracts and merging. A1 and A2 can work concurrently after schema freeze; A3 and A4 use mock typed interfaces until integration. A5 is independent reviewer: evaluate actual results rather than author assertions. No agents should claim unsupported outcomes.

### Milestones (estimated 5–7 focused working days, adjustable)

1. **Day 1:** confirm assumptions, schema/contracts, synthetic generator and hand-audited fixtures; smoke API.
2. **Day 2:** complete deterministic tools and evidence, test invariants, establish rules baseline.
3. **Day 3:** persistence, auth, review/apply, transaction/idempotency and audit.
4. **Day 4:** model adapter, constrained graph, grounding/fallback and UI.
5. **Day 5:** integrate all flows, adversarial tests, held-out benchmark, documentation and container.
6. **Days 6–7:** real local-model evaluation if possible, UX polish, rehearse and record video, review accessible link.

Scope priority: P0 deterministic tools + evidence + review safety + honest demo; P1 real local-model planner/explainer + evaluations; P2 embeddings, React, enhanced observability, hosted static demo. If P1 cannot be verified, present a known working prior AI project for question three or explicitly show the AI experimentation and limitations; don't label template-only workflow as functioning generative AI.

### Definition of done

- Three functional demo workflows, deterministic fixture outputs and clear exception evidence.
- At least one genuine AI-assisted run verified (or explicit limitation and application fallback), with truthful mode reporting.
- Reviewer role can safely approve/apply allowed mock sales/catalog changes; finance remains advisory.
- Security/gov gates and conservation tests pass, failures disclosed.
- Reproducible clean install documented and verified, CI/test report and benchmark artifact attached.
- README includes core business problem, solution, architecture, limitations, screenshots, demo steps, source links and independent-project disclaimer.
- No credentials or identifying/real employer data; no live external write.
- A brief personal creative presentation addresses all three guide themes; accessible without login; link tested in private/incognito session before submission.
- Release zip or repository ready for user review; Git push/publishing only if requested.

## 14. Creative project presentation — target 4:45

**Deliverable:** a narrated screen recording with a short personal introduction, real demonstration (not mock screenshots described as live), and reflection. Prepare six frames/slides or overlay titles. Use your own voice and experience; no employer impersonation. The brief is not the submission itself.

| Time | Visual | What to communicate |
|---|---|---|
| 0:00–0:30 | Face or name + personal timeline | Computer science master's at UC, ~5 years Accenture, career direction |
| 0:30–1:05 | Simple human-AI workflow graphic | Why AI and Data Ops and workforce reinvention; what you hope to learn |
| 1:05–1:45 | Original, nonconfidential examples | Google Finance data/reporting work, UC cost-model apps; strengths in validation and stakeholder translation |
| 1:45–3:45 | Live app: sales run → evidence → reviewer → approved sandbox update; quick finance and catalog panels | Actual working AI mode, deterministic tools, exception handling, review decision, one failure/fallback |
| 3:45–4:20 | Benchmark table with actual results and limitation | Compare rules-only vs AI and describe what you learned; no made-up numbers |
| 4:20–4:45 | Face + closing | Why human expertise matters; how continuous learning fits future work |

### Narration draft (adapt after implementation; around 450 words plus pauses)

**0:00–0:30 — Introduction**  
Hi, I'm Bhanu Prasad Vakkapatla. I'm pursuing a master's in computer science at the University of Cincinnati, after spending nearly five years as a software engineer at Accenture. My work has taken me from backend development to data engineering and business automation. I'm now interested in making AI systems that people can trust in their everyday work.

**0:30–1:05 — Career fit**  
What drew me to OpenSesame is the idea that preparing people for AI means more than providing new tools. It also means helping employees learn how to use them effectively. I'm particularly interested in AI and Data Ops because it brings technology into the daily work of business teams. I want to learn how to turn a loosely defined operational problem into a useful, measurable solution while working with the people who will actually use it.

**1:05–1:45 — Strengths**  
At Accenture, I worked on data automation and validation in a finance environment, where incorrect records could affect reporting. At UC, I developed Streamlit applications around complex Excel-based cost models. Those projects taught me that understanding the business process matters as much as writing the code. I bring experience with software engineering, data quality, and translating business requirements into practical tools.

**1:45–3:45 — Show what you built**  
For this application, I designed SesameFlow AI, an independent prototype using entirely synthetic data. It explores how three teams might work with AI without giving AI unchecked control. [Run the sales request using the actual working model mode. Show what the planner selected and the underlying evidence.] Here, the deterministic rules identify a mismatch between an opportunity stage and its likelihood. Instead of silently changing the record, the system generates a proposed correction with the original value, new value, and reason. [Switch to reviewer, approve and apply to sandbox; show audit log.] Finance uses exact arithmetic to reconcile receipts and leaves ambiguous matches for review. Catalog intelligence identifies incomplete course records and suggests approved metadata tags. [Show one blocked or uncertain example.] The design separates AI explanations from business logic and approval.

**3:45–4:20 — Learning**  
[Insert measured results, sample size, hardware and one limitation only after testing.] The most interesting part for me was discovering where AI adds value and where predictable rules and human judgment are better. I want employees to understand the recommendation and challenge it, not just trust it because it came from an AI system.

**4:20–4:45 — Closing**  
I'm excited about a future where AI reduces repetitive work while people develop new skills and have more time for meaningful decisions. I would like to bring that perspective, along with my engineering and data experience, to OpenSesame and learn from teams solving these problems in practice. Thank you for taking the time to see my work.

Narration is a draft, not proof of completed work. Replace any unimplemented claims with the actual observed behavior, replace bracketed guidance, and personalize to real experience. Do not use confidential client artifacts or assert employer-specific metrics. Record and time the final version; shorten to <=4:45. Upload a shareable recording only after review (e.g., unlisted video or no-login shared link), test as a logged-out viewer. Submit the creative link yourself via official application, not an auto-generated application.

## 15. Final deliverable checklist for implementation agents

- [ ] Source references and clearly labelled design assumptions
- [ ] Git-ready codebase, lockfile, license, .env.example, README
- [ ] Synthetic dataset dictionary, generator, labelled fixture manifest, reproducible seeds
- [ ] Sales, finance, catalog tools and typed API
- [ ] Real model integration when feasible, rules-only fallback and transparent mode
- [ ] Human approval, immutable inputs, idempotent sandbox apply, audit
- [ ] Working UI with role separation, error handling and evidence links
- [ ] Unit/integration/UI/security/evaluation reports with actual observed results
- [ ] Docker/local deployment, cost disclosure and runbook
- [ ] Screenshots/recording plan and authentic personal reflection
- [ ] Creative submission link independently verified by Bhanu before application

**End of brief.**
