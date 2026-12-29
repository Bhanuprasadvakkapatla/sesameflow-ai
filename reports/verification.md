# SesameFlow AI v0.1.1 verification report

Independent portfolio prototype, all synthetic data. Executed locally on Python 3.12.16; platform Linux-6.18.64-x86_64-with-glibc2.41; 9 visible logical CPUs. These local checks used no paid APIs or public deployment.

## Release checks

| Check | Observed result |
|---|---|
| Clean Python 3.12 environment | All pinned runtime packages installed. pip check, compilation and JS syntax passed. |
| Automated suite | 30 of 30 tests passed in 8.884 s. Includes 10 domain, 10 API/governance, 9 AI and 1 static UI test. |
| Chromium 158.0.8127.0 | Two successful end-to-end runs. One used rules and one used automatic routing with live Ollama. |
| Local Ollama 0.40.26 | Qwen2.5 1.5B Q4_K_M on CPU. All three workflows completed with model-selected evidence and no fallback in these three examples. |
| Docker Engine 27.5.1 | Built and ran the image as appuser in an isolated Linux x86_64 VM. HTTP 200 on /readyz, /healthz and /. |
| Workflow validation | actionlint 1.7.12 and docker compose 5.8.1 config passed. |
| Hosted GitHub Actions | The account-wide Actions budget showed a $0 limit with paid usage blocked before upload. See [per-commit CI results](https://github.com/Bhanuprasadvakkapatla/sesameflow-ai/actions/workflows/ci.yml) separately from these local measurements. |

## Live inference

The real Ollama service received local HTTP requests from the application. FastAPI TestClient measured the following single-run wall times on seed 42. The first call includes model startup. This small sample cannot establish a latency percentile.

| Automatic workflow | Time | Findings | Proposals | Selected rules |
|---|---:|---:|---:|---|
| Sales | 12.80 s | 118 | 12 | S-05, S-02, S-04 |
| Finance | 4.44 s | 90 | 0 | F-DUPLICATE, F-REF, F-AMBIGUOUS |
| Catalog | 4.05 s | 93 | 15 | C-02, C-05, C-06 |

The earlier 0.5B trial misrouted requests. The initial 1.5B two-field response format also led to fallback and clarification. The released planner uses a single constrained route and checks it against domain signals. The explainer ranks distinct rule representatives, and the server renders exact messages from validated findings.

Across 22 hand-authored prompts, the final application produced 22 expected outcomes. It accepted 15 local routes, handled five requests through policy checks alone and rejected two unsupported model guesses. Of 17 prompts sent to Ollama, the model matched 15 (88.2%). It guessed catalog for “Hello there” and sales for “Check duplicate records”. Both were converted to clarification. These figures describe one small development fixture. No independent model-quality claim is made.

## Browser and container scope

Playwright signed in, seeded data, inspected evidence, switched roles, approved and applied a change, checked the audit event, branched the sandbox and recomputed the sales findings. S-04 dropped from 12 to 11 after one correction. Five quarantined records were omitted from the new working snapshot. The browser also tested finance, catalog, CSV download and mobile overflow at 390 × 844. No page exceptions or HTTP 4xx/5xx responses occurred in the final two runs.

Docker image 9e93f35b4928 was built using the official Python 3.12 slim Linux AMD64 image and pre-downloaded wheels. Docker ran inside a disposable QEMU VM with no external network, using overlay2 and the legacy builder. The application ran in rules mode with manual HTTP checks. The Compose configuration was validated separately. The browser and Ollama runs used native Uvicorn. No full Compose deployment or hosted BuildKit run is claimed.

The local test client emitted an httpx deprecation warning. UI coverage is limited to Chromium and the tested flows. Code coverage and human effort were not measured. No cloud services or paid inference were used.

## Evaluation

Five distinct RNG seeds (101–105) and stress seed 501; identical anomaly injection scheme with changed generated values, not independent real-world ground truth. Truth labels isolated from tools. Precision/recall calculated per injected rule and row/pair; all 21 evaluated rule classes matched the generated truth for each seed, including stress. No false positives or false negatives in these narrow fixtures. This is validation of implementation against an aligned generator, not a general detection performance estimate.

| Planner | Correct / test prompts | Accuracy | p95 |
|---|---:|---:|---:|
| rules | 22/22 | 100.0% | 0.064 ms |
| ml | 20/22 | 90.9% | 0.149 ms |

ML misses: “Which prospect has no owner?” and “List overdue receivables” both abstained. ML adds no proven accuracy benefit over rules here; default remains rules.

Finance conservation passed all six measured corpora; zero labelled ambiguous receipts automatically allocated. In the five standard held-out catalog seeds, precision@3 was 100% among nonempty ranked results, mean recall@3 was 96.84% with 25 abstentions per 790 validated courses. Tags and texts share the synthetic glossary, so these results are not external curator-quality validation.

### Stress (five repeats, nearest-rank p95 = max for n=5)

| Workflow | Relevant validated rows | Tool p95 | Deterministic repeat |
|---|---:|---:|---|
| Sales | 15,595 | 64.113 ms | Yes |
| Finance | 17,540 | 59.948 ms | Yes |
| Catalog | 10,715 | 444.904 ms | Yes |

Shared validation: 653.274 ms. Stress is an **in-process tool** benchmark, not full API p95; it excludes upload, database writes, network, UI, and AI runtime. API upload caps remain 10k rows/table (stress generated in memory). Finance allocations and cent balances plus duplicate/ambiguous caveats are tested separately.

## Reproduce

Run these commands from the project root. The live checks require a local Ollama instance with qwen2.5:1.5b. Start the web application in a second terminal for the browser test.

```sh
python -m unittest discover -s tests -v
python -m scripts.benchmark --smoke
python -m scripts.verify_ollama
python -m playwright install chromium
VERIFY_LIVE=1 python tests/ui_smoke.py
docker build -t sesameflow-ai:ci .
```

See reports/ollama-live.json, browser-console.txt, ui-verification.md, screenshots/, test-console.txt, docker-build.txt and benchmark.json inside the release. The earlier runtime-verification.json records the original no-server fallback test and ML baseline. No model weights, credentials for external services, container image or third-party installation archives are included.
