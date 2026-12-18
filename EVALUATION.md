# Synthetic document evaluation

48 files, 8 per format, 64 expected invoices. Header values scored by source order before corrections. Missing fields count as errors. Timings include upload, polling and results via FastAPI TestClient and SQLite.

Label embedding model apple-en . Tesseract OCR. No generative model. Repeated PDF and XLSX fixtures, synthetic images with varied labels and amounts. No production or unseen-template accuracy claim.

| Format | Header matches | Completed | Failed | Median seconds | p95 seconds |
|---|---|---|---|---|---|
| CSV | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.063 | 0.068 |
| JPEG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.240 | 0.244 |
| PDF | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.184 | 0.285 |
| PNG | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.299 | 0.429 |
| TIFF | 64/64 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.307 | 0.460 |
| XLSX | 128/128 (100.0%) | 8/8 (100.0%) | 0/8 (0.0%) | 0.067 | 0.071 |
| Overall | 512/512 (100.0%) | 48/48 (100.0%) | 0/48 (0.0%) | 0.236 | 0.371 |
Local digital PDF stress test passed. 1,000 pages, 1,000 unique IDs verified. Upload through completion took 1.292 seconds using PDFKit and SQLite. Synthetic text only, no OCR or LLM.

The measurement covers exact header strings only. Line-item accuracy, live generative inference, real customer files, binary XLS and scanned stress workloads were excluded. Label variants and fixtures were developed alongside the code. These are regression results. The browser did not participate. The optional generative model returned ModelManagerError 1008. The embedding model ran locally. See evaluation.json for individual timings and labels.
