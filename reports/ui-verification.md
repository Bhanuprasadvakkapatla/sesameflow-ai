# Browser verification · v0.1.1

Playwright 1.62.0 drove a standalone Chromium 158.0.8127.0 against local Uvicorn with a new SQLite database for each run. Both the default rules run and the live Ollama run passed. Each test used the visible browser controls to sign in, create seed 42, inspect S-04 evidence, switch to a reviewer, approve and apply one change, check the audit event, return to analyst, create a branch, recompute findings, run finance and catalog, and download CSV. The test checks that no JavaScript page exceptions or HTTP error responses occurred. Browser screenshots from the live run are under screenshots/.

The initial run showed 12 S-04 findings out of 118. After applying a single change the new snapshot had 11 S-04 findings out of 112. Five quarantined raw sales rows are excluded when branching validated records. Only one business exception was corrected.

The desktop viewport was 1440 × 1000. At 390 × 844 the overview was checked for horizontal overflow. This test does not cover every mobile screen, physical devices, other browser engines or an accessibility audit.

## Reproduce

Start the app with a fresh local demo database and default synthetic credentials. In another terminal run the following from the project root.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/ui_smoke.py
```

Set CHROMIUM_PATH to an installed compatible executable to skip the Playwright browser download. For live testing, start the application with MODEL_MODE=local and a running Ollama instance with qwen2.5:1.5b installed. Run `VERIFY_LIVE=1 python tests/ui_smoke.py`. This switches the browser to automatic intent selection and checks the application reports local inference for all three runs.
