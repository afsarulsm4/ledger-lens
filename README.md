# Ledger Lens

An invoice review application for PDFs, images, Excel workbooks and CSV files. Use synthetic documents on a trusted local machine. The demo uses one shared access token and one workspace.

[Submission index](SUBMISSION.md) · [Architecture](ARCHITECTURE.md) · [Database schema](schema.sql) · [Evaluation](EVALUATION.md) · [Browser recording](walkthrough.webm) · [API replay](walkthrough.html)

## Final verification — 19 December 2026

All seven assignment tasks passed the functional checks. The [host log excerpt](evidence/host-verification.txt) records the live Apple model response, Chromium workflow, healthy Docker services and MiniLM retrieval. The [test suite](tests.log) passed 39 tests with no skips. For scope and limitations, see the [evaluation](EVALUATION.md).

The live model returned AB423 and USD 125.00, left the unsupported subtotal empty and missed the supplier Cedar Goods. The separate 1,000-page scan test recovered 977 invoice IDs on the correct pages. Use manual review for financial decisions. These results apply to the tested examples.

## Docker quick start

The [host deployment check](evidence/docker.txt) passed with Docker Engine 29.10.2 and Compose 5.8.1. If the stack is already running, open [Ledger Lens](http://127.0.0.1:8000) and proceed to the [reviewer walkthrough](README.md#reviewer-walkthrough). No rebuild is required to review a running instance.

For a fresh checkout, use Bash, Docker with Compose and BuildKit, OpenSSL, Python 3.11 and uv. Run these commands from the repository root. Python on the host runs the deployment checks. Docker builds the React bundle and installs the server, worker and OCR tools.

```sh
uv venv --python 3.11 .localenv
uv pip install --python .localenv/bin/python -r local.txt
bash deploy.sh
```

The first build downloads large model dependencies. The build cache retains completed downloads. The script creates private credentials under `data/deployment.env`, checks all four services and submits synthetic CSV and PNG files. A successful run ends with `Deployment checks passed` and leaves the application running.

Open [the dashboard](http://127.0.0.1:8000) and enter the APP_TOKEN value from the private file. If you exported APP_TOKEN before deployment, use that value instead. Keep credentials out of screenshots and submissions. Set APP_PORT before deployment if port 8000 is occupied. The [interactive API reference](http://127.0.0.1:8000/docs) accepts an Authorization header containing `Bearer`, a space and the token.

For an existing stack using the generated defaults, inspect status with `docker compose --env-file data/deployment.env ps`. Preserve DB_PASSWORD for the lifetime of the database volume. The containers use PostgreSQL, Redis and Celery. Keyword search and OCR work by default. New Compose deployments default to sentence-transformers/all-MiniLM-L6-v2. The first semantic query downloads the model to the shared private cache. Allow outbound model access or set EMBED_MODEL to a preinstalled path inside the containers. Existing deployments keep their settings until updated. Apple system models require local macOS execution. No remote generative provider is enabled by default.

## Local setup

Use Python 3.11, uv, Node.js 22 or newer with npm, and Tesseract with English data on PATH. Run commands in the repository root. The prebuilt local Python environment is ignored by Git.

```sh
uv venv --python 3.11 .localenv
source .localenv/bin/activate
uv pip install --python .localenv/bin/python -r local-requirements.txt -r requirements-test.txt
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

The Apple path processes up to 6,000 characters per page and uses schema-constrained header extraction. The prompt requests empty values for unknown fields. Omissions and incorrect assignments remain possible. Model values are accepted only if present in source text. Evidence checks cannot establish that an amount belongs to a particular field. Review uncertain results. The normal worker flags generation failures and retains rule-based extraction. No remote AI service is enabled by default.

## Reviewer walkthrough

1. Upload [invoices.pdf](samples/invoices.pdf), [ledger.xlsx](samples/ledger.xlsx) and [correction.csv](samples/correction.csv) together. These are synthetic Orbit invoices. Wait for all three files to complete.
2. Select the PDF and workbook, then choose **Compare selected**. Both invoice IDs should match.
3. Compare the workbook with the CSV. INV00000 has a total of 110 in the workbook and 120 in the CSV. INV00001 appears only in the workbook.
4. Open the CSV and inspect **Source 1**. Its subtotal of 100 plus tax of 10 supports a total of 110. Change the total to 110, enter a reason and choose **Save correction**.
5. Compare the same pair again. INV00000 should now match. INV00001 remains unmatched. A duplicate warning can remain because the same invoice appears in more than one file.
6. Search for INV00000 in keyword mode. Review the three source documents. Use the [API replay](walkthrough.html) to see how an unreadable file behaves on retry.

## Verification

Use the local setup above for development checks. The semantic test requires an available encoder. The live model probe needs an enabled Apple model or configured HTTP provider. Run `python check_submission.py` to verify the packaged evidence without regenerating it. The commands below can replace recordings and evaluation outputs, so use a separate checkout to reproduce them.


```sh
python -m unittest -v
python concurrent_check.py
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

## Review safeguards and isolated verification

Differing values for one field remain null until reviewed. Read the original source and enter a correction with a reason. Numeric equivalents such as 110 and 110.00 agree. A repeated invoice can appear more than once, each with its own source references and a duplicate warning. Ambiguous groups cannot automatically match another file. Distinct item rows with common spreadsheet headers can still belong to a single invoice.

The parser recognizes four-column item tables with common header aliases and reordered columns. Merged cells, unusual number formats and multi-invoice layouts without repeated header boundaries still require manual review. These changes apply to new processing. No migration rewrites prior records or corrections.

To independently test the revision on a Mac with Swift, Apple Intelligence, Docker and Playwright configured, run `bash verify_revision.sh` after the local setup and frontend build. It runs the strict live probe and browser test, then creates a randomly named Docker project with synthetic data on a loopback port. It checks CSV and OCR jobs and tests semantic and hybrid retrieval against unrelated controls. Its cleanup removes the temporary containers and their test volumes only. The browser test refreshes the local recording on success. Each run writes `data/revision-host.log` locally. The submission includes the [verified excerpt](evidence/host-verification.txt). This does not upgrade a running deployment.

## Limits and AI disclosure

The demo lacks tenant isolation, individual reviewer identities, upload process isolation and durable recovery of interrupted jobs. Search scans records. Evidence is per source unit. Heuristics can misgroup complex tables or repeated invoice IDs. Excel formulas use cached values. The local measurements do not establish real-world accuracy or production throughput. See [security notes](SECURITY.md) before using real data.

Codex assisted with planning, implementation, testing, debugging, dependency remediation and documentation. The HTTP prompt is in prompt.txt with Invoice.model_json_schema() appended. The Apple prompt and schema are in extract.swift. Local label classification examples are in semantic.py. Human review and independent evaluation are pending.
