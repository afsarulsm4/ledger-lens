# Implemented architecture

The [19 December host run](evidence/host-verification.txt) verified the four-service Docker path and stored 42 vectors from sentence-transformers/all-MiniLM-L6-v2 in PostgreSQL. The Apple generation probe ran on macOS. The Chromium test used the compiled React UI with FastAPI TestClient. These checks were independent.

```mermaid
flowchart LR
  Browser[React static bundle] --> API[FastAPI and bearer token]
  API --> Files[Private upload directory]
  API --> DB[(SQLite or PostgreSQL)]
  API --> Pool[Local worker threads]
  API -. optional .-> Redis[Redis and Celery]
  Pool --> Parser
  Redis --> Parser
  Files --> Parser[PDFKit or PyMuPDF, Pillow, Tesseract, Excel, CSV]
  Parser --> Extract[Rules and optional local or remote AI]
  Extract --> Checks[Decimal arithmetic and missing fields]
  Checks --> DB
  API --> Compare[Cross-document comparison]
  Compare --> DB
  API --> Search[Keyword and cosine search]
  Search --> Embed[Apple English or sentence-transformers]
  Search --> DB
```

The demo stores one workspace per deployment. Thread mode uses two workers. Each file gets its own status. A failed retry clears prior source text and starts from the original. Source identifiers point to PDF pages, image frames or sheet rows. Corrections use optimistic revision checks and append prior values to history. Duplicate flags and comparisons are computed when requested.

```mermaid
erDiagram
  documents ||--o{ sources : contains
  documents ||--o{ invoices : produces
  documents ||--o{ history : records
  documents ||--o{ embeddings : caches
  documents {
    text id PK
    text batch
    text name
    text ext
    text hash
    text status
    int done
    text error
    float created
  }
  sources {
    text doc FK
    int n
    text location
    text body
  }
  invoices {
    text id PK
    text doc FK
    int revision
    text payload
    text refs
    text errors
  }
  history {
    text doc FK
    float created
    text event
  }
  embeddings {
    text doc FK
    text model
    text digest
    text vector
  }
```

See schema.sql for composite keys. Embeddings are calculated on first search, stored as JSON and invalidated on correction. Cosine ranking boosts item descriptions by 25 percent. Hybrid search gives exact substring matches a score of one and scores other results by similarity. Scores are ranking weights, not probabilities. Search scans the workspace, so latency at production scale is unverified.
