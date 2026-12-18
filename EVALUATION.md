# Synthetic document evaluation

64 files across seven formats, with separate scanned and digital PDF groups. 80 expected invoices. Header values scored by source order before corrections. Missing fields count as errors. Timings include upload, polling and results via FastAPI TestClient and SQLite.

SCAN uses image-only PDFs. Tests cover header accuracy on generated examples, excluding generalization to new suppliers.

The run used Tesseract and Apple English sentence embeddings for label matching. Generative inference was disabled. PDF and XLSX fixtures repeat. Image labels and amounts vary. These results measure synthetic regression performance.

Header accuracy counts exact string matches across eight fields per expected invoice. Completion and failure rates use submitted files as the denominator. A file can complete with validation warnings. The p95 is the nearest-rank 95th percentile. Each format has eight observations, so its p95 is the slowest run. [Raw records](evaluation.json) include expected values, extracted JSON and elapsed seconds.

| Format | Header matches | Completed | Failed | Median seconds | p95 seconds |
|---|---|---|---|---|---|
| CSV | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.066 | 0.067 |
| JPEG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.237 | 0.240 |
| PDF | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.070 | 0.138 |
| PNG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.239 | 0.242 |
| SCAN | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.261 | 0.264 |
| TIFF | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.243 | 0.247 |
| XLS | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.067 | 0.072 |
| XLSX | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.068 | 0.186 |
| Overall | 640/640 (100.0%) | 64/64 (100.0%) | 0/64 (0.0%) | 0.210 | 0.261 |

Exact line items matched 80 of 80 expected, with 80 predicted. Precision 100.0%, recall 100.0%, F1 100.0%. The fixture has one Cable purchase of two units per invoice. Matches require the correct invoice ID, description, quantity, unit price and amount. Multiple-item generalization is unmeasured.

## Digital PDF stress test

Local digital PDF stress test passed. 1,000 pages, 1,000 unique IDs verified. Upload through completion took 1.814 seconds using PyMuPDF and SQLite. Synthetic text only, no OCR or LLM.

## OCR comparison on five fonts

[40 synthetic cases](ocr-variants.json) tested eight identifiers per font across Arial, Courier New, Times New Roman, Trebuchet MS and Verdana. The original native-resolution pass matched 31/40 (77.5%). The revised approach matched 33/40 (82.5%). No previously correct case regressed in this group. Seven cases still failed, including O/0 and Q/0 substitutions. The test can be reproduced on macOS with `python ocr_variants.py`.

## Scanned stress workload

The original 1,000-page run matched 724 invoice IDs to their source page in 215.731 seconds. The updated preprocessing measures ink bands before OCR. It scales large printed lines to 90% using bicubic resampling and leaves smaller text at the existing resolution. It never replaces letters with digits based on the expected identifier pattern. This workload uses a repeated template with distinct zero-padded IDs. The scale was selected using a subset of these examples, so these results measure regression performance on that workload.

The previous OCR benchmark used the same 48,766,285-byte image-only PDF workload. It produced 1,000 records in 216.266 seconds. **977/1,000 exact invoice ID and page matches (97.7%)** improved on 724/1,000 (72.4%) by 25.3 percentage points. Twenty-three IDs still failed the exact comparison. Review uncertain identifiers against the original. Timings were collected on the local Mac with SQLite and Tesseract 5.5.5. Other development tests ran during this measurement. No Docker throughput measurement is implied.

## Verification after the assignment review

[Automated output](tests.log) covers 24 existing and 15 new tests with no failures or skips. The [API observations](evidence/revision-api.txt) use temporary SQLite, Apple English embeddings and FastAPI TestClient. They do not demonstrate a live generative model or Docker inference.

| Task | Evidence from this revision | Scope |
|---|---|---|
| 1. Processing | All 64 files completed. Legacy XLS, multi-sheet XLSX, mixed PDF, JPEG, PNG, TIFF, CSV and failure recovery were exercised. | PASS on tested inputs |
| 2. Extraction | Conflicting totals of 230 and 110 returned null and both values in a warning. Four table variations passed. Mocked generation could not override conflicts. The live local encoder extracted RG923 and Harbor from unfamiliar labels in test_embedding_label_evidence. | Parser PASS. Live generation pending |
| 3. Validation | A repeated PDF produced two records with one item each and two duplicate warnings. Repeated page blocks and identical spreadsheet rows were flagged. Distinct spreadsheet items stayed grouped. Unrelated edits preserved conflicts. | PASS on regression cases |
| 4. API | Auth, upload, status, results, history, search, retry, revision conflicts, comparisons and corrections passed. | PASS in-process |
| 5. Search | For “vehicle repair”, keyword search returned no hits. Semantic and hybrid ranked “Automobile maintenance” above two unrelated controls. | Local PASS. Docker inference pending |
| 6. Frontend | The production build and static asset test passed. The earlier browser capture predates the revision. | Build PASS. Fresh Chromium pending |
| 7. Evaluation | Labeled dataset, measured timings, stress workload and negative cases. | PASS on synthetic evaluation |

[Concurrent check](evidence/load.txt) used four concurrent clients with two local workers. All 40 jobs returned the expected total. The input mix was 30 CSV and 10 PNG uploads. This small local run cannot establish sustained production throughput. The scan test was running concurrently.

The live Apple model invocation returned ModelManagerError 1008 in the sandbox. Chromium launch was denied by macOS (1100), and Docker socket access was denied. The prior deployment and browser records are historical evidence only.

The [revised scan run](scan-result.txt) processed the same 1,000 image-only pages in 217.014 seconds and retained 977/1,000 exact ID and page matches. It ran with the initial conflict and grouping changes while further regression work continued. The later same-page segmentation and placeholder checks were covered by the final 39-test suite and the 64-file evaluation. The OCR preprocessing itself was unchanged.
