# TransformoDocs — Report Diagrams (Mermaid source)

Paste any block into https://mermaid.live → Export PNG (scale 3, white bg).
Save as `fig_5_1_flowchart.png`, `fig_7_1_architecture.png`, etc.
No Mermaid installed locally; the live editor is the fastest path.

---

## Figure 5.1 — System Flowchart

```mermaid
flowchart TD
    A([Start]) --> B[Document submitted<br/>Web UI or REST API]
    B --> C{Authenticated?}
    C -- No --> R1[401 Unauthorized<br/>log event]
    C -- Yes --> D[Compute MIME from<br/>file header + signature]
    D --> E{Format in<br/>allow-list?}
    E -- No --> R2[Reject: unsupported format<br/>write audit log]
    E -- Yes --> F{Text layer<br/>chars/page ≥ threshold?}
    F -- No --> G[Classify as<br/>NON-MACHINE-READABLE]
    F -- Yes --> H[Create job<br/>status = QUEUED]
    G --> H
    H --> I[Enqueue to worker]
    I --> J[Pre-process:<br/>render, deskew, binarise]
    J --> K[OCR token extraction<br/>bbox + confidence]
    K --> L[Layout analysis<br/>region labels + reading order]
    L --> M[Semantic tagging +<br/>accessibility metadata]
    M --> N[Generate tagged PDF /<br/>DOCX / XML-JSON]
    N --> O[Store artefact in<br/>object storage]
    O --> P[Index text + metadata]
    P --> Q[Append audit record<br/>status = COMPLETED]
    Q --> S[Update compliance<br/>dashboard + SSE notify]
    S --> T([Return result location])
    R1 --> U([End])
    R2 --> U
    T --> U
```

---

## Figure 7.1 — Proposed System Architecture

```mermaid
flowchart TB
    subgraph PL["Presentation Layer"]
        UI["React SPA<br/>Upload · Status · Dashboard · Search"]
    end

    subgraph AL["API Layer — FastAPI"]
        API["REST API<br/>JWT auth · API keys · SSE status stream"]
        GW["Ingestion Gateway<br/>MIME + signature + text-layer probe"]
    end

    subgraph PR["Processing Layer — async workers"]
        W1["Pre-process"]
        W2["OCR — PyTesseract"]
        W3["Layout Analysis — LayoutLM"]
        W4["Semantic Tagging — spaCy / LLM"]
        W1 --> W2 --> W3 --> W4
    end

    subgraph TL["Transformation Layer"]
        G1["Tagged PDF"]
        G2["DOCX"]
        G3["XML / JSON"]
    end

    subgraph PE["Persistence"]
        PG[("PostgreSQL<br/>metadata · jobs · audit")]
        OS[("Object Storage<br/>S3 / MinIO")]
        IX[("Search Index<br/>Elasticsearch")]
    end

    CD["Compliance Dashboard"]

    UI -->|HTTPS/JSON| API
    API --> GW
    GW -->|reject| PG
    GW -->|valid → queue| W1
    W4 --> G1 & G2 & G3
    G1 & G2 & G3 --> OS
    W1 & W2 & W3 & W4 --> PG
    G1 & G2 & G3 --> IX
    PG --> CD
    CD --> UI
    IX --> API
    OS --> API
```

---

## Figure 8.1 — DFD Level 0

```mermaid
flowchart LR
    U["End User"]
    A["Administrator"]
    E["External System<br/>(API client)"]

    P(("0<br/>TransformoDocs"))

    D1[("D1 Document Store")]
    D2[("D2 Metadata &amp; Audit DB")]
    D3[("D3 Search Index")]

    U -->|"document, query"| P
    P -->|"machine-readable output,<br/>status, search results"| U
    A -->|"policies, allow-list"| P
    P -->|"compliance report, logs"| A
    E -->|"document via API key"| P
    P -->|"JSON result, artefact URL"| E
    P <-->|"artefacts"| D1
    P <-->|"job + audit records"| D2
    P <-->|"indexed content"| D3
```

---

## Figure 8.2 — DFD Level 1

```mermaid
flowchart TB
    U["End User / API Client"]
    A["Administrator"]

    P1(("1.0<br/>Ingestion<br/>Validation"))
    P2(("2.0<br/>Pre-process<br/>&amp; OCR"))
    P3(("3.0<br/>Layout Analysis &amp;<br/>Semantic Tagging"))
    P4(("4.0<br/>Output<br/>Generation"))
    P5(("5.0<br/>Indexing &amp;<br/>Retrieval"))

    D1[("D1 Document Store")]
    D2[("D2 Metadata &amp; Audit DB")]
    D3[("D3 Search Index")]

    U -->|"file + token"| P1
    A -->|"allow-list policy"| P1
    P1 -->|"accepted file"| D1
    P1 -->|"rejected: reason"| D2
    P1 -->|"job = QUEUED"| P2
    D1 -->|"page images"| P2
    P2 -->|"token stream + bbox"| P3
    P3 -->|"structured page tree"| P4
    P4 -->|"PDF / DOCX / XML"| D1
    P4 -->|"artefact metadata"| P5
    P5 -->|"indexed text"| D3
    P2 & P3 & P4 -->|"stage status + timings"| D2
    P5 -->|"ranked results"| U
    P4 -->|"artefact link"| U
    D2 -->|"compliance report"| A
```

---

## Figure 8.3 — Use Case Diagram

```mermaid
flowchart LR
    EU(["👤 End User"])
    AD(["👤 Administrator"])
    EX(["⚙ External System"])

    subgraph SYS["TransformoDocs"]
        UC1["Upload Document"]
        UC2["Validate Format"]
        UC3["Transform Document"]
        UC4["View Transformation Status"]
        UC5["Search Documents"]
        UC6["Export Machine-Readable Output"]
        UC7["Configure Policies"]
        UC8["Review Compliance Report"]
    end

    EU --- UC1
    EU --- UC4
    EU --- UC5
    EU --- UC6
    AD --- UC7
    AD --- UC8
    EX --- UC1
    EX --- UC4
    EX --- UC6

    UC1 -.->|include| UC2
    UC1 -.->|include| UC3
    UC3 -.->|include| UC6
```

---

## Figure 8.4 — Class Diagram

```mermaid
classDiagram
    class User {
        +UUID user_id
        +string email
        +string role
        +string password_hash
        +login()
        +authorise(action)
    }
    class Document {
        +UUID doc_id
        +string filename
        +string mime_type
        +datetime upload_time
        +bool machine_readable
        +validate()
    }
    class TransformationJob {
        +UUID job_id
        +string status
        +datetime started_at
        +datetime finished_at
        +transition(to)
    }
    class ExtractedContent {
        +UUID page_id
        +int page_no
        +text text_layer
        +json structure_tree
    }
    class AccessibilityReport {
        +UUID report_id
        +float score
        +date issued_on
        +json violations
        +computeScore()
    }
    class AuditLog {
        +UUID log_id
        +string event
        +string actor
        +datetime timestamp
    }

    User "1" --> "0..*" Document : owns
    Document "1" --> "1..*" TransformationJob : has
    TransformationJob "1" --> "1..*" ExtractedContent : produces
    TransformationJob "1" --> "1" AccessibilityReport : yields
    TransformationJob "1" --> "0..*" AuditLog : appends
```

---

## Figure 8.5 — Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ JOBS : "has"
    JOBS ||--o{ EXTRACTED_PAGES : produces
    JOBS ||--|| ACCESSIBILITY_REPORTS : yields
    JOBS ||--o{ AUDIT_LOGS : appends

    USERS {
        uuid user_id PK
        varchar email UK
        varchar role
        varchar password_hash
    }
    DOCUMENTS {
        uuid doc_id PK
        uuid user_id FK
        varchar filename
        varchar mime_type
        timestamptz upload_time
        varchar sha256
        bool machine_readable
    }
    JOBS {
        uuid job_id PK
        uuid doc_id FK
        varchar status
        timestamptz started_at
        timestamptz finished_at
        int retry_count
    }
    EXTRACTED_PAGES {
        uuid page_id PK
        uuid job_id FK
        int page_no
        text text_layer
        json structure_tree
    }
    ACCESSIBILITY_REPORTS {
        uuid report_id PK
        uuid job_id FK
        numeric score
        date issued_on
    }
    AUDIT_LOGS {
        uuid log_id PK
        uuid job_id FK
        varchar event
        varchar actor
        timestamptz timestamp
    }
```

---

## Figure 8.6 — Sequence Diagram: Document Transformation

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as Core API (FastAPI)
    participant GW as Ingestion Gateway
    participant Q as Job Queue
    participant W as Worker
    participant OCR as OCR Engine
    participant LY as Layout Model
    participant ST as Object Storage
    participant DB as PostgreSQL
    participant IX as Search Index

    U->>API: POST /documents/upload (multipart, JWT)
    API->>GW: validate(file)
    GW->>GW: MIME + signature + text-layer probe

    alt fails validation
        GW-->>API: 422 {reason}
        API->>DB: INSERT audit_log (rejected)
        API-->>U: 422 rejection detail
    else passes
        API->>DB: INSERT document + job (QUEUED)
        API->>ST: PUT source artefact
        API->>Q: publish job_id
        API-->>U: 202 {job_id, statusUrl}
    end

    U->>API: GET /documents/{id}/status-stream (SSE)
    Q->>W: deliver job (ack required)
    W->>ST: GET pages
    W->>DB: UPDATE job → EXTRACTING
    W->>OCR: extract tokens + bbox
    OCR-->>W: token stream, confidence
    W->>DB: UPDATE job → PARSING
    W->>LY: region classification
    LY-->>W: labels + reading order
    W->>W: semantic tagging → accessibility metadata
    W->>ST: PUT tagged PDF / DOCX / JSON
    W->>IX: index text + metadata
    W->>DB: UPDATE job → COMPLETED + audit row
    W-->>Q: ack
    DB-->>API: status change
    API-->>U: SSE event → COMPLETED + artefact URL
```

---

## Where the source diagrams stand

- §9.4 tables match `backend/app/models/models.py` — open that file and align column
  names before final submission.
- Repo reality check: `backend/` is FastAPI + SQLite (`transformo_docs.db`), `frontend/` is a
  plain `js/app.js` SPA, not React. The report claims React + PostgreSQL + Spring Boot hybrid.
  Either rewrite the report to the code, or plan the migration and mark Stage I as proposed
  architecture. Fix before the viva, not after.
