# Ledger Lens | AI-Powered Document Intelligence System

Ledger Lens turns business documents into searchable invoice records. A reviewer can check the source, compare invoices with a workbook, correct a discrepancy and keep an audit history.

**Start with the [recorded browser workflow](walkthrough.webm)** or open the [offline API replay](walkthrough.html) locally. For a hands-on review, follow the [setup and sample walkthrough](README.md). The [deployment evidence](evidence/docker.txt) records a successful run of the four-service stack.

## Final result — 19 December 2026

**Seven functional tasks passed. All nine deliverables are included.** The [final host evidence](evidence/host-verification.txt) covers the probes that previously could not run in the sandbox. The [evaluation](EVALUATION.md) separates those results from the synthetic accuracy benchmarks.

The ZIP contains a source snapshot and the review materials. To inspect history instead, run `git clone LedgerLens-Final.bundle LedgerLens` from the folder containing the bundle. Both packages contain the same committed files.

## Assignment coverage

| Task | Implementation | Verification |
|---|---|---|
| 1. Document processing | [Pipeline](pipeline.py) and [Excel readers](excel.py) handle PDF, JPG, PNG, TIFF, XLSX, XLS and CSV. PDF pages can combine native text and scans. | Multi-sheet Excel, legacy XLS, mixed PDF, OCR, unreadable files and retry appear in the [test log](tests.log). |
| 2. AI extraction | The Invoice and Item models in [pipeline.py](pipeline.py) produce eight header fields and line items. Optional embeddings and generative models supplement deterministic parsing. | [Labeled cases](evaluation.json), [live model probe](live_ai.py) and tests for unsupported model values. |
| 3. Validation | Decimal checks, missing fields, duplicate candidates, OCR uncertainty and comparisons across PDF–PDF and PDF–Excel pairs. | [Automated tests](test_system.py) and [sample reconciliation](README.md#reviewer-walkthrough). |
| 4. REST API | [FastAPI](app.py) handles batch uploads, job status, results, sources, corrections, history, comparisons, retries and search. Celery processes Docker jobs. | [Deployment probe](deployment_check.py) checks authentication, CSV, PNG OCR and retrieval. |
| 5. Database and search | [SQL schema](schema.sql) stores sources, invoices, history and embeddings. [Semantic search](semantic.py) supports English vectors alongside keyword search. | MiniLM ranked the correct document first in both semantic and hybrid modes. PostgreSQL held 42 embeddings. |
| 6. Frontend | [React dashboard](frontend/main.jsx) provides upload, progress, review, correction and search. | [Chromium test](browser_test.py), [result](browser-result.txt) and [video](walkthrough.webm). |
| 7. Testing and evaluation | [Evaluation script](evaluate.py), [digital stress test](stress.py), [scanned stress test](scanned_stress.py) and [font comparison](ocr_variants.py). | [Measured results and limitations](EVALUATION.md). All 24 automated tests passed without skips. |

## Nine submission deliverables

1. **Source repository** — The local Git repository contains the application, worker, frontend, fixtures and tests. The ZIP is a source snapshot. The Git bundle preserves the commit history.
2. **Setup instructions** — [README](README.md) covers Docker and local execution.
3. **Architecture and database** — [Component and entity diagrams](ARCHITECTURE.md) and [SQL definitions](schema.sql).
4. **Backend and frontend** — [Compose stack](compose.yaml), [Dockerfile](Dockerfile) and [launch script](deploy.sh).
5. **Processing pipelines** — [Parsers and validation](pipeline.py), [workbooks](excel.py) and [fixtures](fixtures.py).
6. **Automated tests and results** — [Suite](test_system.py), [regression cases](test_revision.py), [test output](tests.log) and [final host checks](evidence/host-verification.txt).
7. **Evaluation report** — [Report](EVALUATION.md), [raw labels and outputs](evaluation.json), [scan log](scan-result.txt) and [font cases](ocr-variants.json).
8. **Recorded walkthrough** — [Browser video](walkthrough.webm) and [timed API replay](walkthrough.html).
9. **Prompts and disclosure** — [AI disclosure](README.md#limits-and-ai-disclosure), [HTTP prompt](prompt.txt), [Apple instructions and schema](extract.swift) and [label examples](semantic.py).

## What the evidence establishes

- **Docker** — The final isolated stack reported healthy API, Celery worker, Redis and PostgreSQL services. The application and OCR probes passed. Keyword search returned no matches for “vehicle repair”. Semantic and hybrid search both ranked “Automobile maintenance” first at 0.9358. The verification script then removed its temporary stack and test volumes.
- **Browser** — Chromium exercised the compiled frontend with an in-process FastAPI transport. The Docker probe independently exercised the deployed HTTP service. The browser recording does not measure Docker latency.
- **Accuracy** — All 640 header values matched in the small synthetic dataset. The larger scanned workload matched 977 of 1,000 invoice IDs to the correct page. The two tests use different inputs and scoring criteria.
- **Generative AI** — The earlier Apple response incorrectly repeated the total as the subtotal. After the safeguard, the live probe returned AB423 and 125.00 and left the unsupported subtotal empty. The supplier Cedar Goods was present in the source but missing from the response. The probe did not require supplier recovery. The separate 64-file evaluation used no generative model.

Use synthetic inputs in this single-workspace demo. See [security and operating limits](SECURITY.md). The [original plan](IMPLEMENTATION_PLAN.md) describes design targets. The architecture document describes the implementation.
