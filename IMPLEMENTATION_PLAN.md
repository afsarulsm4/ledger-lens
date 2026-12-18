# AI-Powered Document Intelligence System

Implementation plan for Ai Engineer Task 1.3.pdf • Five working days • Design only

## Scope and decisions

An employee uploads a batch, follows progress, inspects source evidence for each invoice, reconciles it against other files, corrects discrepancies and searches the resulting records. A file can contain several invoices and an invoice can span pages. Receipts may lack fields that invoices normally contain. Preserve those gaps.

Plan for one developer and a single-host Docker Compose demonstration. Thousands of incoming documents per day and approximately 1,000 pages per PDF are workload requirements to test. Capacity depends on page mix, hardware and model quotas. Do not claim production throughput from a small benchmark.

## Architecture

```mermaid
flowchart LR
  UI[React review dashboard] --> API[FastAPI REST service]
  API --> OBJ[(Private file storage)]
  API --> DB[(PostgreSQL + pgvector)]
  DB --> D[Job dispatcher]
  D --> Q[Redis / Celery]
  Q --> P[Parsing and OCR workers]
  OBJ --> P
  P --> DB
  Q --> E[Extraction workers]
  E <--> L[Approved LLM provider]
  E --> DB
  Q --> V[Validation and reconciliation]
  V --> DB
  Q --> I[Embedding and indexing workers]
  I --> DB
```

Use Python for both API and workers so parsing, financial rules and Pydantic contracts are shared. React with TypeScript and Vite supports a small internal dashboard. PostgreSQL provides transactions, full-text search and vector search together. Start with a private mounted volume shared by API and workers. Use opaque storage keys so a later move to object storage requires only a storage adapter.

PostgreSQL owns job state. Each stage commits outputs and pending downstream jobs together. A dispatcher publishes pending jobs to Redis and periodically recovers expired leases. Workers claim by job ID and upsert by run, stage and unit. A duplicate delivery must produce one result. Separate CPU-heavy OCR from rate-limited model calls. Track page counts, queue delay, stage duration, retries, model usage and peak worker memory by run ID.

**Proposed repository layout** — backend for routes and domain logic, workers for pipeline tasks, frontend for React, migrations for schema changes, prompts for versioned extraction instructions, tests for fixtures and suites, evaluation for labels and reports, docs for diagrams, decisions, disclosure and walkthrough.

## Task 1 — Document processing

1. Stream each upload to private staging storage, calculate SHA-256, inspect signature and extension, enforce configurable byte, decompression and pixel limits, then register the file and run. Reject unsupported, encrypted or unreadable input with an actionable reason. Isolate failures by file.
2. Inspect PDF pages with PyMuPDF. Prefer native text with coordinates. For sparse or garbled pages, render only that page at a configurable resolution, rotate, deskew and enhance contrast with OpenCV, then run Tesseract. Preserve OCR confidence and bounding boxes. Handle mixed PDFs page by page.
3. Decode JPG, PNG and every TIFF frame with Pillow. Reuse the OCR path. Retry poor scans once with alternate preprocessing, then flag unreadable regions for review. Preserve originals.
4. Use openpyxl read-only mode for XLSX, xlrd for XLS and a streaming CSV reader with encoding and delimiter checks. Iterate sheets, identify header aliases, retain row and cell references, preserve leading zeros where available and record ambiguous dates. Use cached formula results only. Flag missing caches and never execute macros.
5. Start with 10-page ranges and bounded concurrent workers. Checkpoint individual pages, release rasters immediately, assemble results in source order and retry only missing units. Process spreadsheets in row batches. Throttle large jobs so short uploads can progress.

**Acceptance** — Cover all seven formats, a mixed scan, multiple sheets and a corrupt sibling in one batch. Interrupt a 1,000-page run and verify all page indices are accounted for exactly once after recovery. Measure memory and elapsed time separately for digital and scanned workloads.

## Task 2 — AI information extraction

1. Reconstruct reading order and table rows from source coordinates. Group pages using invoice identifiers, supplier headers, page numbering and continuation markers. Split spreadsheet records by mapped invoice keys. Send uncertain boundaries to review.
2. Define a versioned JSON contract with invoice_number, invoice_date, supplier_name, customer_name, subtotal, tax, total, currency and line_items. Each item carries description, quantity, unit_price and amount. Use nullable fields, ISO dates, explicit currency codes and decimal strings. Distinguish an unknown list from an observed empty list.
3. Map unambiguous spreadsheet columns directly. Send unresolved fields and document text in bounded invoice sections to a schema-constrained LLM. Treat source text as untrusted data. Require source references, prohibit guessing and disable model tools. Keep prompts, model ID and schema version with each run.
4. Validate structure and check cited values against source text or cells after normalization. Retain raw evidence, location and uncertainty reason per field. Return null for missing or unsupported values. Flag competing candidates. Retry invalid JSON once, then retain partial evidence for review.
5. Merge continuation tables by source row identity, excluding repeated headers. Preserve identical purchases on different rows. Avoid feeding an entire large PDF into one request.

**Acceptance** — Test a multi-invoice PDF, a two-page invoice, a receipt with missing tax, ambiguous currency and misleading instructions in a document. Every populated field must have traceable evidence or an audited human correction.

## Task 3 — Validation and cross-verification

- Parse with Decimal. Validate required fields by record type, dates, numeric syntax, currency precision and sign. Flag ambiguous separators and unsupported credit notes. Never replace missing tax with zero.
- Compare quantity × unit price with row amount, sum of net rows with subtotal, and subtotal + tax with total. Include explicit discounts and shipping once when their basis is known. Start with one currency minor unit of tolerance per comparison. Mark unknown tax basis or missing operands as unverifiable.
- Detect repeated files by hash. Find potential duplicate invoices by normalized supplier and invoice number, then compare date, currency and total. Preserve originals. Distinguish supporting ledger entries from duplicate payable invoices.
- Let reviewers select two source sets for PDF–PDF or PDF–Excel comparison. Match on supplier and invoice number, then compare dates, currencies, amounts and item rows by SKU or unambiguous description. Group ledger rows first. Keep ambiguous, unmatched, matched and conflicting records separate. Never auto-merge fuzzy matches or convert currencies.
- Store rule ID, severity, field path, expected and observed values, difference and both evidence references. Revalidate corrected records and related matches. Retain previous findings for audit.

**Acceptance** — Test rounding at and beyond tolerance, missing values, duplicate candidates, repeated line items, unmatched rows and conflicting totals in both comparison modes. Blocking issues prevent approval until resolved or explicitly overridden with a recorded reason.

## Task 4 — Backend API and job control

All routes below use /api/v1. Authenticate employees, scope every read and write to their workspace and require reviewer privileges for corrections and approval.

| Method and route | Contract |
|---|---|
| POST /batches | Multipart files, per-file acceptance or error, batch and document IDs, 202 for queued work |
| GET /batches/{id} and GET /documents/{id}/status | Stage, completed and failed units, total when known, latest run and retry eligibility |
| GET /documents/{id}/results | Paginated invoices, current revision, evidence and findings |
| GET /documents/{id}/sources/{unit} | Authorized page preview or sheet range |
| GET /search | Query, mode, filters, cursor, ranked snippets and source links |
| PATCH /invoices/{id} | Changed fields, reason and expected revision, return 409 on stale edit |
| POST /invoices/{id}/approve | Check findings and record reviewer decision |
| POST /documents/{id}/retry | New run linked to failed run, reuse verified outputs and preserve edits |
| POST /comparisons and GET /comparisons/{id} | Selected inputs, asynchronous status and paginated differences |

Use queued → processing → completed, partial or failed. Track review separately as pending, needs review or approved. Return stable error codes and request IDs. Support idempotency keys for submissions and retries. Retry transient timeouts and provider throttling with backoff and jitter up to three attempts. Stop on permanent input errors. Surface failed units and prevent stale workers from overwriting newer revisions.

**Acceptance** — Exercise upload through search via API, duplicate requests, stale edits, unauthorized access, worker restart, provider outage and retry. OCR and AI must run outside HTTP requests.

## Task 5 — Database and search

Use UUID primary keys, timestamps and workspace scope. Foreign keys enforce ownership. Apply versioned migrations.

| Table | Main columns and relationships |
|---|---|
| workspaces, users, memberships | Workspace and user IDs, role, unique membership |
| batches, documents | Batch owner, document batch ID, filename, type, bytes, hash, storage key, current run |
| runs, jobs, events | Document, parent run, stage, unit, attempt, lease, status, counters, errors and timestamps |
| source_units | Run, page or sheet range, text, layout JSON, OCR quality, unique run and locator |
| invoices, revisions | Document, current revision, review state, immutable version, extracted JSON, normalized searchable fields, actor, reason and model metadata |
| line_items, evidence | Revision, row ordinal, decimals, field path, source unit, box or cell, raw excerpt |
| findings | Revision, rule, severity, expected, observed, status and resolution |
| comparisons, matches | Input sets, left and right revision IDs, match status, differences and evidence |
| search_chunks | Document, source unit, optional revision, text, tsvector, embedding and model version |

Index workspace plus hash, supplier plus invoice number, date, currency, total and status. Use GIN for text and pgvector cosine search with a pinned local embedding model. Start with exact vector ranking and benchmark before adding HNSW. Split text by page or logical table section. Combine keyword and semantic ranks using reciprocal rank fusion, deduplicate by document and return matching evidence. Apply workspace and metadata filters to both searches. Exclude superseded revisions immediately and reindex edits asynchronously. Keep original text searchable as source evidence. Fall back to keyword mode with a visible warning if embeddings fail.

**Acceptance** — Find exact invoice numbers, supplier/date ranges and paraphrased descriptions. Verify updated values, stable pagination and isolation between workspaces.

## Task 6 — React dashboard

1. **Upload** — Multi-file picker and drag-and-drop, per-file validation, upload progress and batch receipt.
2. **Processing** — Poll active jobs every two seconds with backoff, display stage and page counts, show partial failures and retry only eligible jobs. Resume tracking after refresh.
3. **Review** — Show a lazy-loaded page or sheet beside editable fields and line items. Link each issue to its evidence, highlight uncertainty, show before/after changes and require a reason. Handle stale revisions without losing unsaved changes.
4. **Compare** — Select documents, filter by match status, show both sources and amounts side by side, navigate to corrections and refresh affected comparisons.
5. **Search** — Switch between keyword, semantic and hybrid modes. Filter supplier, date, amount, currency and review state. Show snippets, empty states and accessible keyboard controls.

**Acceptance** — A reviewer can upload, inspect, correct, approve, compare and rediscover a record after refresh. Test loading, error and permission states.

## Task 7 — Testing and evaluation

- Start fixtures on day one. Use pytest for parser, OCR, extraction contract, reconciliation and financial rules. Run integration tests with real PostgreSQL, Redis and a worker. Mock the model for deterministic CI. Run separate live-model evaluation. Use Playwright for the main reviewer workflow.
- Target 50 labeled files across all formats, including low-quality scans, missing data, multiple invoices and multiple sheets. Use synthetic or authorized redacted examples. Reserve 10 for development and 40 for held-out evaluation, separating supplier templates and keeping related pairs together. Record actual counts and limitations. Keep corrupt fixtures and the large-file stress suite separate.
- Label invoice boundaries, header fields, item rows, absent values and expected discrepancies. Manually verify labels before freezing the test set. Match predicted invoices by source location and identity, count missed invoices as missed fields and report extra predictions.
- Run a fixed workload from upload to searchable results. Record hardware, worker count, model and prompt versions, input mix, cache state, concurrency, retries and elapsed time. Repeat the load test with concurrent small uploads. Capture peak memory and pages per minute. Report timeouts explicitly.

| Metric | Measurement |
|---|---|
| Header extraction accuracy | Correct normalized nonmissing reference fields divided by all populated reference fields, overall and per field |
| Unsupported values | Predictions for absent reference fields divided by absent reference fields |
| Line-item quality | Precision, recall and F1 after one-to-one row matching using normalized description and numeric values |
| Processing time | Median and p95 end-to-end duration, broken down by format and stage |
| Document success and failure | Fully completed files and failed files each divided by all submitted evaluation files. Report partial and rejected shares separately so outcomes sum to 100% |
| Review and reconciliation | Review share and discrepancy precision/recall against labeled pairs |

**Acceptance** — Publish reproducible commands, test results, raw counts, measured metrics and representative errors. Separate pre-correction extraction accuracy from human-reviewed results. Report incomplete runs honestly. No metrics have been measured at planning time.

## Security and operational checks

Use TLS in deployment, private encrypted storage, restricted database credentials and secrets outside Git. Run parsers in isolated workers with resource limits. Sanitize previews and logs. Send only approved minimum content to an external model. If approval or credentials are unavailable, use an approved local model or disclose the live evaluation gap. Define retention and deletion for originals, derivatives, embeddings and backups before real data use. Test access denial and restore a backup in staging.

## Five-day implementation sequence

| Day | Work and exit checkpoint |
|---|---|
| 1 | Set up repository, Compose, migrations, authentication, API contracts, fixtures and evaluation harness. Prove upload → worker → persisted native PDF text → status. Check model access and start large-file baseline. |
| 2 | Finish OCR, image, spreadsheet and CSV paths. Add checkpoints, segmentation, schema extraction and evidence. Run mixed-format and restart tests. Freeze held-out labels. |
| 3 | Implement validation, both comparison modes, audit revisions, results, retry and search. Verify the full API flow and begin dashboard integration. |
| 4 | Complete dashboard, correction and approval flows. Run browser, access-control, failure and 1,000-page tests. Fix bottlenecks and freeze model configuration. |
| 5 | Run held-out evaluation and regression suite, investigate failures, document limitations, verify clean setup, record walkthrough and package submission. |

The biggest schedule risks are OCR runtime, model quotas and labeling effort. Start long runs early. If time is tight, defer visual polish, approximate vector indexing and deployment automation. Retain every required workflow and disclose any unverified scale target.

## Submission checklist

- [ ] Git repository with source, migrations and dependency locks.
- [ ] README with prerequisites, environment template, setup, run, test and troubleshooting instructions.
- [ ] Architecture diagram and schema updated to match the implementation.
- [ ] Working backend and frontend with a reproducible demo account.
- [ ] Sample PDF, image, Excel and CSV pipelines demonstrated.
- [ ] Automated tests and saved results.
- [ ] Evaluation report with actual metrics, dataset description and limitations.
- [ ] Recorded walkthrough covering upload, progress, evidence, discrepancy, correction, search and failed-job recovery.
- [ ] Versioned AI prompts and disclosure of AI-assisted development, including planning and human verification.
