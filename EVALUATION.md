# Synthetic document evaluation

64 files across seven formats, with separate scanned and digital PDF groups. 80 expected invoices. Header values scored by source order before corrections. Missing fields count as errors. Timings include upload, polling and results via FastAPI TestClient and SQLite.

SCAN uses image-only PDFs. Tests cover header accuracy on generated examples, excluding generalization to new suppliers.

Label embedding model apple-en . Tesseract OCR. No generative model. Repeated PDF and XLSX fixtures, synthetic images with varied labels and amounts. No production or unseen-template accuracy claim.

| Format | Header matches | Completed | Failed | Median seconds | p95 seconds |
|---|---|---|---|---|---|
| CSV | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.009 | 0.085 |
| JPEG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.239 | 0.300 |
| PDF | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.069 | 0.144 |
| PNG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.239 | 0.305 |
| SCAN | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.262 | 0.322 |
| TIFF | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.245 | 0.305 |
| XLS | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.016 | 0.065 |
| XLSX | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.067 | 0.184 |
| Overall | 640/640 (100.0%) | 64/64 (100.0%) | 0/64 (0.0%) | 0.188 | 0.305 |

Local digital PDF stress test passed. 1,000 pages, 1,000 unique IDs verified. Upload through completion took 1.734 seconds using PyMuPDF and SQLite. Synthetic text only, no OCR or LLM.

Exact line items matched 80 of 80 expected, with 80 predicted. Precision 100.0%, recall 100.0%, F1 100.0%. The fixture has one Cable purchase of two units per invoice. Matches require the correct invoice ID, description, quantity, unit price and amount. Multiple-item generalization is unmeasured.
