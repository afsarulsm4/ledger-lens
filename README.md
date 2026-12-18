# Ledger Lens

An implementation in progress for the seven document intelligence tasks. Use synthetic files locally. See [implemented architecture](ARCHITECTURE.md), [schema](schema.sql), [measured results](EVALUATION.md) and [recorded API walkthrough](walkthrough.html). Open the HTML recording locally. The original plan describes additional production targets.

## Run the tested local backend

On this Mac, open a terminal in the project folder. The Python 3.11 environment is already installed locally. For another machine install local.txt in a virtual environment, add Tesseract with English data to PATH and install PyMuPDF outside macOS. The macOS fallback uses PDFKit via osascript.

```sh
# For a fresh clone, first run uv venv --python 3.11 .localenv
# Then run uv pip install --python .localenv/bin/python -r local.txt
source .localenv/bin/activate
# Optional on macOS with English embeddings installed
swiftc embed.swift -o .localenv/bin/embed
export AI_LABELS=1
export APP_TOKEN="$(openssl rand -hex 32)"
printf '%s\n' "$APP_TOKEN"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs and use the Authorization header with Bearer followed by a space and the generated token. The React sign-in expects only the token. Keep the token private. Data stays in data/ unless DATA_DIR is set. Use one server process in local mode.

## Full dependencies and dashboard

With package registry access, run the following before starting the server.

```sh
uv pip install --python .localenv/bin/python -r requirements.txt
(cd frontend && npm ci && npm run build)
```

Then open http://127.0.0.1:8000/ after restarting the server. For the PostgreSQL, Redis and Celery variant, install Docker Compose and run the following with APP_TOKEN still set. Keep DB_PASSWORD stable for the database volume.

```sh
export DB_PASSWORD="$(openssl rand -hex 24)"
docker compose up --build
```

Set EMBED_MODEL to a locally accessible sentence-transformers model or a downloadable model ID for semantic search. The local Mac build automatically uses .localenv/bin/embed when present. Without either option use keyword mode and leave AI_LABELS unset. Set AI_LABELS=1 only with a working encoder. The classifier matches unknown labels to prototype sentences in semantic.py and copies literal values. Review all inferred fields. For optional Apple generative extraction compile swiftc extract.swift -o .localenv/bin/extract and set APPLE_LLM=1 only after testing the executable. That mode failed locally with ModelManagerError 1008. Set LLM_URL to an approved chat completions endpoint, LLM_MODEL to its model ID and LLM_KEY to its credential. This sends up to 24,000 characters per non-tabular unit to that endpoint. Leave unset for local rules only. No external AI provider was called during testing.

## Walkthrough

1. Upload a PDF and a CSV with matching invoice identifiers. Use test_system.py for sample headers and labeled text. For plain text line items the supported pattern is Item followed by a colon, description, quantity, price and amount separated by vertical bars.
2. Follow the unit count until completed. Open the document and select a source to inspect the extracted text. A completed job can still require review.
3. Select two files and compare. The comparison endpoint uses supplier and invoice number, then compares remaining fields including ordered line items. Change an incorrect total, provide a correction reason and save. Compare again.
4. Search for the invoice number. Upload a corrupt image to exercise the failure and retry controls. A corrupt original requires a new upload.

## Verification

```sh
# Build frontend first. Install optional test tools for XLS and Chromium
uv pip install --python .localenv/bin/python -r requirements-test.txt
python -m playwright install chromium
python -m unittest -v
python browser_test.py
python walkthrough.py
python replay.py
python evaluate.py
python stress.py
```

Tests use a temporary SQLite database and disable remote providers. The negative test intentionally logs two image failures. The evaluation overwrites evaluation.json with per-file evidence and prints a summary. See EVALUATION.md and tests.log for measured local results.

## Current limits

- The local execution path uses SQLite and two threads. The React build, OOXML fallback, native English embeddings and label classifier were exercised. Docker, the legacy XLS parser, openpyxl, browser automation and generative inference remain unverified. The sandbox could not resolve npm or PyPI hosts. The two Excel libraries are included in requirements.txt.
- Shared bearer access is for one trusted demo workspace. No per-user audit identity, approval workflow, tenant isolation, malware scanning, production secrets management or enforced retention. Keep private financial data out of this prototype.
- Page grouping and label parsing are heuristic. Source references identify units, without field bounding boxes. Model substring checks cannot establish semantic correctness. Complex tables, discounts, spreadsheet formulas, ambiguous dates and repeated invoice IDs need further work.
- Jobs store progress but retry starts over and crashes can strand jobs. Retrieval scans documents and computes embeddings on demand. Durable dispatch, checkpoint recovery, pgvector indexes, model retries and production load testing are outstanding.
- The dashboard uses JavaScript JSX, exposes line items as JSON and shows up to 100 search results. Browser verification, held-out evaluation and scanned stress runs remain outstanding. The recording covers the API.

## AI disclosure

Codex assisted with planning, application code, tests, documentation and local verification. prompt.txt contains the HTTP extraction instructions. The runtime appends Invoice.model_json_schema(). The local generative prompt is in extract.swift and the embedding prototypes are in semantic.py. Development requests covered architecture, implementation, testing, security remediation and verification. Human review and independent evaluation are pending.
