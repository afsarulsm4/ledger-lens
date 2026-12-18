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

The local automated run passed 24 tests with no skips. The host Chromium workflow passed and generated the walkthrough. The host Apple generation probe recovered the exact invoice number and total. It also assigned the total to a subtotal that was not specified, so the two checked fields do not establish complete model accuracy. A regression test verifies that this unsupported subtotal is now discarded. The revised check was tested against the saved response pattern, not a new live inference. Financial outputs still require review.

Docker Engine 29.10.2 was reported by the host. Compose configuration validated with Compose 5.8.1. The project sandbox denied Docker socket access. The host command to verify the live stack is `bash deploy.sh 2>&1 | tee data/docker-deploy.log`. A successful run ends with “Deployment checks passed” after checking four services, authenticated CSV and PNG processing, and PostgreSQL records.
