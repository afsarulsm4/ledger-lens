# Synthetic document evaluation

64 files across seven formats, with separate scanned and digital PDF groups. 80 expected invoices. Header values scored by source order before corrections. Missing fields count as errors. Timings include upload, polling and results via FastAPI TestClient and SQLite.

SCAN uses image-only PDFs. Tests cover header accuracy on generated examples, excluding generalization to new suppliers.

The run used Tesseract and Apple English sentence embeddings for label matching. Generative inference was disabled. PDF and XLSX fixtures repeat. Image labels and amounts vary. These results measure synthetic regression performance.

Header accuracy counts exact string matches across eight fields per expected invoice. Completion and failure rates use submitted files as the denominator. A file can complete with validation warnings. The p95 is the nearest-rank 95th percentile. Each format has eight observations, so its p95 is the slowest run. [Raw records](evaluation.json) include expected values, extracted JSON and elapsed seconds.

| Format | Header matches | Completed | Failed | Median seconds | p95 seconds |
|---|---|---|---|---|---|
| CSV | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.010 | 0.083 |
| JPEG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.241 | 0.358 |
| PDF | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.070 | 0.079 |
| PNG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.241 | 0.366 |
| SCAN | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.264 | 0.382 |
| TIFF | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.246 | 0.314 |
| XLS | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.015 | 0.069 |
| XLSX | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.068 | 0.126 |
| Overall | 640/640 (100.0%) | 64/64 (100.0%) | 0/64 (0.0%) | 0.180 | 0.358 |

Exact line items matched 80 of 80 expected, with 80 predicted. Precision 100.0%, recall 100.0%, F1 100.0%. The fixture has one Cable purchase of two units per invoice. Matches require the correct invoice ID, description, quantity, unit price and amount. Multiple-item generalization is unmeasured.

## Digital PDF stress test

Local digital PDF stress test passed. 1,000 pages, 1,000 unique IDs verified. Upload through completion took 1.699 seconds using PyMuPDF and SQLite. Synthetic text only, no OCR or LLM.

## OCR comparison on five fonts

[40 synthetic cases](ocr-variants.json) tested eight identifiers per font across Arial, Courier New, Times New Roman, Trebuchet MS and Verdana. The original native-resolution pass matched 31/40 (77.5%). The revised approach matched 33/40 (82.5%). No previously correct case regressed in this group. Seven cases still failed, including O/0 and Q/0 substitutions. The test can be reproduced on macOS with `python ocr_variants.py`.

## Scanned stress workload

The original 1,000-page run matched 724 invoice IDs to their source page in 215.731 seconds. The updated preprocessing measures ink bands before OCR. It scales large printed lines to 90% using bicubic resampling and leaves smaller text at the existing resolution. It never replaces letters with digits based on the expected identifier pattern. This workload uses a repeated template with distinct zero-padded IDs. The scale was selected using a subset of these examples, so these results measure regression performance on that workload.

The rerun used the same 48,766,285-byte image-only PDF workload. It produced 1,000 records in 216.266 seconds. **977/1,000 exact invoice ID and page matches (97.7%)** improved on 724/1,000 (72.4%) by 25.3 percentage points. Twenty-three IDs still failed the exact comparison. Review uncertain identifiers against the original. Timings were collected on the local Mac with SQLite and Tesseract 5.5.5. Other development tests ran during this measurement. No Docker throughput measurement is implied.
