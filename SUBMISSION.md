# Assignment evidence

| Deliverable | Files and checks |
|---|---|
| 1. Git repository | Local repository with frontend, API, workers and extraction pipeline. No remote publication. |
| 2. Setup instructions | [README](README.md), dependency manifests, [host checks](verify_host.sh) and [Docker launch script](deploy.sh). |
| 3. Architecture and data model | [Flow and ER diagrams](ARCHITECTURE.md) and [SQL schema](schema.sql). |
| 4. Backend and frontend | [FastAPI](app.py) and [React](frontend/main.jsx). The host Chromium run covered login, two uploads, processing status, comparison, source inspection, correction and search against an in-process API. |
| 5. Processing pipelines | [Document ingestion](pipeline.py), [Excel](excel.py), [semantic retrieval](semantic.py). Tests cover all seven input formats, native and scanned PDF pages and multiple sheets. |
| 6. Tests | [Suite](test_system.py), [results](tests.log), [browser test](browser_test.py), [deployment probe](deployment_check.py). |
| 7. Evaluation | [Measured results](EVALUATION.md), [raw cases](evaluation.json), [evaluation generator](evaluate.py), [digital](stress.py) and [scanned](scanned_stress.py) stress tests. |
| 8. Recorded walkthrough | [Chromium capture](walkthrough.webm) and [offline API walkthrough](walkthrough.html). The API replay includes corrupt input and retry. |
| 9. AI prompts and disclosure | [HTTP prompt](prompt.txt), [Apple instructions](extract.swift), [label prototypes](semantic.py) and [disclosure](README.md#limits-and-ai-disclosure). |

## Scope of verification

The measured suite uses synthetic data, SQLite and local workers. The browser uses an intercepted HTTP transport backed by the real FastAPI application. The deployment probe has passed in-process. Docker deployment requires an installed engine. See [security notes](SECURITY.md) for limitations and audit provenance.

The final local automated run passed 21 tests without skips. The Chromium recording predates the OCR confirmation control. That control's API behavior was verified separately. The initial live Apple generation returned invalid JSON. A structured generation helper compiled, but an independent successful inference is still required. Run bash verify_host.sh to repeat Chromium, generation and Docker availability checks. The browser and generation logs are saved separately under data/. Docker was unavailable on the host. Run bash deploy.sh with a running Docker engine to verify deployment.
