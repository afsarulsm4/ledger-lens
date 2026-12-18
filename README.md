# Ledger Lens

An invoice review application for PDFs, images, Excel workbooks and CSV files. Use synthetic documents on a trusted local machine. The demo uses one shared access token and one workspace.

[Submission index](SUBMISSION.md) · [Architecture](ARCHITECTURE.md) · [Database schema](schema.sql) · [Evaluation](EVALUATION.md) · [Browser recording](walkthrough.webm) · [API replay](walkthrough.html)

## Local setup

Use Python 3.11, uv, Node.js 22 or newer with npm, and Tesseract with English data on PATH. Run commands in the repository root. The prebuilt local Python environment is ignored by Git.

```sh
uv venv --python 3.11 .localenv
source .localenv/bin/activate
uv pip install -r local-requirements.txt -r requirements-test.txt
python -m playwright install chromium
(cd frontend && npm ci && npm run build)
```

On recent macOS with Swift and the English sentence embedding installed, compile the local semantic encoder. The optional second command builds the Apple Foundation Models integration using the macOS 27 SDK. Skip the Apple commands on other platforms.

```sh
swiftc embed.swift -o .localenv/bin/embed
swiftc extract.swift -o .localenv/bin/extract
```

For semantic search on other platforms, install sentence-transformers and set EMBED_MODEL to an accessible model directory or approved model identifier. The first use may download weights. Keyword search works independently. Enable AI_LABELS=1 only with a working encoder. The classifier maps unfamiliar labels to invoice fields and preserves literal source values.

```sh
export APP_TOKEN="$(openssl rand -hex 32)"
printf '%s\n' "$APP_TOKEN"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and paste the token. For /docs, use the Authorization header with Bearer followed by a space and the token. Data persists under data/ unless DATA_DIR is set. Use one local server process. Rebuild frontend and restart the API after editing React source.

## Generative extraction

Run `python live_ai.py` on the Mac before enabling APPLE_LLM=1. It sends one synthetic invoice to the Apple system model and checks the exact reference and total with no rule-based fallback. If LLM_URL is set, the probe uses the configured HTTP provider instead. Set LLM_URL to an approved chat completions endpoint, LLM_MODEL to the model identifier and LLM_KEY to the credential. Leave APPLE_LLM unset for HTTP mode. Never commit secrets. The HTTP path sends up to 24,000 characters per non-tabular unit outside the application.

The Apple path processes up to 6,000 characters per page and uses schema-constrained header extraction. Unknown fields remain empty. Model values are accepted only if present in source text. Evidence checks cannot establish that an amount belongs to a particular field. Review uncertain results. The normal worker flags generation failures and retains rule-based extraction. No remote AI service is enabled by default.

## Docker deployment

Install and start a Docker engine with Compose v2 supporting --wait. Finish local Python setup for the smoke test. From the repository root run `bash deploy.sh`. The script checks engine availability, stores generated demo credentials in a private ignored data/deployment.env file, validates Compose, builds one shared API and worker image and waits for API, Celery, PostgreSQL and Redis health checks. It checks authentication, CSV parsing, PNG OCR, extracted fields, source text and search. It also queries PostgreSQL for the two probe jobs. A successful probe leaves the stack running. Set APP_PORT if port 8000 is occupied.

Use the token in data/deployment.env unless APP_TOKEN was provided by the calling shell. Preserve DB_PASSWORD for the life of the database volume. Use the same credentials for subsequent Compose operations. If using the generated defaults, run `docker compose --env-file data/deployment.env down` to stop services without deleting their volumes. The Linux containers use PostgreSQL, Redis and Celery. They cannot use Apple system models. Configure an approved HTTP provider and EMBED_MODEL separately. Docker is optional for the local demo.

## Reviewer walkthrough

1. Upload several files. Watch each file's progress and open a completed document. Choose a source number to see page or row text.
2. Select two files to match supplier and invoice number. Look for unmatched entries, missing values or conflicting totals.
3. Enter corrected values with a reason and save. Compare again and search for the invoice. Retry transient failures. Replace permanently corrupt originals with readable files.

## Verification

```sh
python -m unittest -v
python browser_test.py
python live_ai.py
python evaluate.py
python stress.py
python scanned_stress.py
python ocr_variants.py  # macOS system fonts
python walkthrough.py
python replay.py
```

The browser test uses real Playwright Chromium and the compiled bundle, routing requests directly to FastAPI TestClient. It records walkthrough.webm. This tests the UI through persistence, without TCP or Docker. The API replay records separate synthetic requests to walkthrough.cast and packages them as offline HTML. The unit suite and evaluations use temporary SQLite databases and disable external generation. Negative tests deliberately submit unreadable files. The scanned stress run takes several minutes. See tests.log and evaluation.json for evidence.

## Limits and AI disclosure

The demo lacks tenant isolation, individual reviewer identities, upload process isolation and durable recovery of interrupted jobs. Search scans records. Evidence is per source unit. Heuristics can misgroup complex tables or repeated invoice IDs. Excel formulas use cached values. The local measurements do not establish real-world accuracy or production throughput. See SECURITY.md before using real data.

Codex assisted with planning, implementation, testing, debugging, dependency remediation and documentation. The HTTP prompt is in prompt.txt with Invoice.model_json_schema() appended. The Apple prompt and schema are in extract.swift. Local label classification examples are in semantic.py. Human review and independent evaluation are pending.
