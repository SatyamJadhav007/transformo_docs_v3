# AI_CONTEXT.md — TransformoDocs, Machine-Readable Project Context

> Purpose: single source of truth for an AI generating slides, docs, or answers.
> **Verification status: every claim below was grep-verified against the codebase.** Items without code backing are flagged. See §17 for what is deliberately absent.

---

## 1. Identity

| Field | Value |
|---|---|
| Name | TransformoDocs |
| Category | Intelligent Document Processing (IDP) + Retrieval-Augmented Generation (RAG) |
| Owner | iamproxman / Manas Shinde |
| Remote | https://github.com/iamproxman/transformo_docs_v3 |
| Interfaces | Web SPA dashboard, REST API, Telegram bot |
| Deployment shape | single-org, local disk, SQLite, Docker Compose (2 services) |

---

## 2. Repository Layout (verified files)

```
Transformo_docs/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI app, CORS, static mount, routers
│   │   ├── config.py                   # pydantic-settings (GEMINI_API_KEY, DATABASE_URL, UPLOAD_DIR)
│   │   ├── database.py                 # engine, SessionLocal, Base
│   │   ├── api/documents.py            # upload, list, detail, preview, file, reprocess, SSE, stats, seed
│   │   ├── api/search.py               # GET /search , POST /search/ask
│   │   ├── api/health.py               # GET /health
│   │   ├── models/models.py            # 7 tables (see §6)
│   │   ├── schemas/schemas.py          # Pydantic contracts
│   │   └── services/
│   │       ├── document_processor.py   # state machine orchestration
│   │       ├── ocr_service.py          # PyMuPDF probe → Tesseract → Gemini Vision
│   │       ├── llm_service.py          # Gemini extraction / classification / RAG
│   │       ├── search_service.py       # tokenizer, synonyms, weighted scoring
│   │       ├── storage_service.py      # 41-line local-disk helper (path creation only)
│   │       └── validation_service.py   # MIME / size / integrity
│   ├── requirements.txt
│   └── app dir + transformo_docs.db
├── frontend/ (index.html, css/styles.css, js/app.js)   # vanilla ES6, no build step
├── telegram_bot/bot.py                                 # python-telegram-bot async v20+
├── sample_docs/                                        # demo corpus
├── diagrams/, Reference_docs/                          # spec, paper, survey
├── generate_test_docs.py                               # generates sample docs, NOT a test suite
├── docker-compose.yml                                  # api + telegram_bot
├── start.sh / start_bot.sh
└── README.md / HOW_IT_WORKS.md / TECHNICAL_ARCHITECTURE.md / TODO.md
```

---

## 3. Stack — verified versions and rationale

| Layer | Tech | Constraint in `requirements.txt` | Where | Why |
|---|---|---|---|---|
| API | FastAPI + Uvicorn | `fastapi>=0.110.0`, `uvicorn[standard]>=0.28.0` | `app/main.py` | async I/O for slow OCR/LLM calls; `StreamingResponse` enables SSE; auto OpenAPI |
| ORM | SQLAlchemy | `>=2.0.28` | `database.py`, `models/` | typed models, relationships, eager loading |
| DB | SQLite | `DATABASE_URL=sqlite:///...` | `config.py` | zero-config, ACID, adequate for single-org demo |
| Validation | Pydantic v2 + pydantic-settings | `>=2.6.4`, `>=2.2.1` | `schemas/`, `config.py` | typed contracts + env parsing |
| PDF text | PyMuPDF | `>=1.23.26` | `ocr_service.py:46-57` | sub-100 ms native text-layer probe, avoids OCR |
| OCR | PyTesseract + Pillow | `>=0.3.10`, `>=10.2.0` | `ocr_service.py` | offline CPU OCR for scanned body text |
| Vision + LLM | Google Gemini (`google-genai` + legacy `google-generativeai`) | `>=0.3.0`, `>=0.4.1` | `llm_service.py` | multi-modal reading of logos/badges; JSON-mode extraction; RAG reasoning |
| Multipart | python-multipart | `>=0.0.9` | `api/documents.py` | upload handling |
| Async I/O | httpx, aiofiles | `>=0.27.0`, `>=23.2.1` | bot → API | async HTTP + async file writes |
| Frontend | HTML5 / CSS3 / ES6 | none | `frontend/` | no bundler, native `fetch` + `EventSource` |
| Bot | python-telegram-bot async | v20+ | `telegram_bot/bot.py` | async media ingestion, mobile demo surface |
| Deploy | Docker Compose | v3.8 | `docker-compose.yml` | reproducible 2-service stack, shared `./storage` |

**Gemini fallback chain (exact, `llm_service.py:18-23`)**: `gemini-3.5-flash` → `gemini-2.5-flash` → `gemini-flash-latest` → `gemini-pro-latest`. Loops until success, else `RuntimeError("All Gemini model candidates failed.")`.

> README/HOW_IT_WORKS still mention `gemini-1.5-*`; that is stale. The code is authoritative.

---

## 4. Runtime topology (verified)

```
Web SPA ─┐
Telegram ─┼─ HTTP/multipart ─► FastAPI /api/v1 ─┬─► document_processor (state machine)
REST ─────┘                                     ├─► search_service (scoring)
                                                └─► llm_service (Gemini)
                                                        │
                                       SQLite  +  ./storage  (local disk)
```

Compose: `api` on 8000, `telegram_bot` with `API_BASE_URL=http://api:8000/api/v1`, `depends_on: api`, volume `./storage:/app/storage`, both `restart: always`.

---

## 5. API surface (verified routes, prefix `/api/v1`)

**documents** (`api/documents.py`)
| Method | Path |
|---|---|
| POST | `/documents/init` |
| POST | `/documents/{id}/upload-binary` |
| POST | `/documents/upload` (batch multipart, 202) |
| POST | `/documents/seed-samples` |
| POST | `/documents/reprocess-all` |
| POST | `/documents/{id}/reprocess` |
| GET | `/documents` |
| GET | `/documents/pipeline-feed` |
| GET | `/documents/stats` |
| GET | `/documents/{id}` |
| GET | `/documents/{id}/file` |
| GET | `/documents/{id}/preview` |
| GET | `/documents/{id}/status-stream` (SSE, `text/event-stream`) |
| DELETE | `/documents/{id}` |

**search**: `GET /search`, `POST /search/ask`. **health**: `GET /health`.
No auth dependency on any route.

---

## 6. Data model — 7 tables (`models/models.py`, verified `__tablename__`)

| Table | Key columns |
|---|---|
| `organizations` | `id, name, storage_quota_bytes (default 10 GB), created_at` |
| `users` | `id, org_id(FK), email(unique), password_hash, full_name, role(default USER), is_active, created_at, updated_at` |
| `documents` | `id, org_id(FK), original_filename, mime_type, size_bytes, sha256, storage_bucket, storage_key, source_kind, page_count, doc_type, doc_type_confidence, ocr_mean_confidence, status, status_message, processing_ms, structured_data(JSON), created_at, completed_at, indexed_at` |
| `document_text` | `id, document_id(FK unique), full_text, char_count, word_count, created_at` — table name is **singular** |
| `extracted_fields` | `id, document_id(FK), field_key, field_label, data_type, value_text, value_number, value_date, value_bool, currency_code, confidence, page_no, extractor(default GEMINI_AI)` |
| `processing_jobs` | `id, document_id(FK), job_type(default PROCESS_DOCUMENT), status(default PENDING), attempt, max_attempts(3), idempotency_key(unique), error_code, error_message, created_at` |
| `job_events` | immutable transition audit log, FK `document_id` |

Enums (verified):
- `DocStatus`: `UPLOADED, QUEUED, ROUTING, EXTRACTING, CLASSIFYING, PARSING, INDEXING, COMPLETED, FAILED, DEAD_LETTER`
- `SourceKind`: `NATIVE_PDF, SCANNED_PDF, HYBRID_PDF, IMAGE, OFFICE, UNKNOWN`

**Important nuance**: `organizations`/`users` tables and the `role` column exist, and `ensure_default_org()` seeds org `00000000-0000-0000-0000-000000000001`. But there is **no login/signup endpoint and no JWT/bcrypt/HTTPBearer code anywhere** (grep-verified empty). So: multi-tenant schema is present, authentication is not implemented.

---

## 7. Processing pipeline — `document_processor.py`

Documented order (code comment line 38): `UPLOADED → QUEUED → ROUTING → EXTRACTING → CLASSIFYING → PARSING → INDEXING → COMPLETED`, with `FAILED` and `DEAD_LETTER` terminal-ish states.

1. **ROUTING** — PyMuPDF sums alphanumeric chars over pages; if `total_alphanumeric / page_count > 15` the PDF is treated as native text (`ocr_service.py:56-57`). Otherwise scanned/OCR path. `source_kind` recorded.
2. **EXTRACTING** — native PDF: vector text. Scanned PDF/image: Tesseract, then Gemini Vision. Merge rule: if Gemini text is longer than 10 chars it is primary (confidence set 0.95, or 0.96 when extra Tesseract-only tokens are appended), else Tesseract fallback.
3. **CLASSIFYING** — Gemini returns `doc_type` + `doc_type_confidence` (+ summary); heuristic/regex fallback exists.
4. **PARSING** — Gemini returns strict JSON `extracted_fields[]`; previous rows for that doc are deleted then re-inserted into `extracted_fields`.
5. **INDEXING** — `document_text.full_text` + counts written, `indexed_at` set.
6. Every transition creates a `JobEvent`; `processing_jobs` holds the job/attempt record with `idempotency_key` and `max_attempts=3`.

Execution runs in FastAPI `BackgroundTasks` (in-process threads). Batch rescan uses module-level `ThreadPoolExecutor(max_workers=4)` (`api/documents.py:276`).

---

## 8. Search algorithm — exact weights (`search_service.py:130-230`, verified)

Tokenize with `re.findall(r'[a-zA-Z0-9\-\_]+')`, drop stopwords, expand via `SYNONYM_MAP`.

| Signal | Points |
|---|---|
| Query implies doc type and doc matches (`DOC_TYPE_ALIASES`) | `+0.45` |
| Exact full-query match in full text or filename | `+0.40` |
| Token in extracted field value/label/key | `+0.35` |
| Token in `doc_type` | `+0.30` |
| Token in full text | `+0.25 + min(freq*0.03, 0.15)` |
| Token in filename | `+0.20` |
| Token in `structured_data` JSON | `+0.20` |
| Synonym in full text | `+0.15` |
| Synonym in filename | `+0.10` |
| Token-coverage boost | `(matched_tokens / total_tokens) * 0.30` |

Normalisation: `max_possible = 0.45 + 0.40 + len(tokens)*0.35 + 0.30`; score divided by that, clamped to `<= 0.99`. Documents with no matched token are skipped; normalised `score < 0.05` is filtered out.

Synonym examples (verbatim): `hospital → medical, patient, clinic, discharge, doctor, physician, diagnosis, treatment, ward, icu, admission`; `dipex → exhibition, srijan, visitor, pass, working models`; `resume → cv, curriculum, vitae, experience, education, skills`.
`DOC_TYPE_ALIASES` maps `hospital/medical/clinic/patient → HOSPITAL_BILL | MEDICAL_RECORD`, `invoice/bill → INVOICE | HOSPITAL_BILL`.

**GAP**: no embeddings, no vector index. Grep for `pgvector|chroma|qdrant|faiss|sentence-transformers|embedding|cosine` across `backend/app` returns **zero matches**. Search is pure lexical + synonym scoring.

---

## 9. RAG design (`llm_service.py`)

1. Retrieve candidates via `SearchService` scoring over SQLite.
2. Prompt Gemini to answer only from provided context.
3. Model must emit `USED_SOURCES: ["file1.png", ...]`.
4. Backend parses the manifest, filters candidates to only the cited files, strips the block, returns answer + source list → UI renders source chips.

Purpose: citations reflect what the model used, not everything retrieved.

---

## 10. Frontend (`frontend/`)

Vanilla ES6 SPA, dark glassmorphism, CSS custom-property tokens. Upload with progress, `EventSource` subscription to `/documents/{id}/status-stream`, document table, field inspector, inline preview, search tab, RAG drawer with source chips, "Rescan All".

## 11. Telegram bot (`telegram_bot/bot.py`)

Async python-telegram-bot v20+ over `httpx` to the API. Photo/PDF upload, `/search`, `/ask`, plain-text messages auto-routed to RAG, HTML-escaped output.

---

## 12. Optimizations actually in the code

- **Native-text probe before OCR** — avoids OCR entirely on digital PDFs (threshold `>15` alnum chars/page).
- **Merged multi-OCR** — Gemini Vision primary, Tesseract-only tokens appended for recall.
- **Parallel rescan** — `ThreadPoolExecutor(max_workers=4)`; repo docs claim ~75% faster batch rescan.
- **Payload slimming** — `structured_data` stores only `{doc_type, doc_type_confidence, summary}` (`document_processor.py:133-137`), fields live in `extracted_fields`. Repo docs claim >50% smaller responses.
- **SSE instead of WebSocket polling** for live status.
- **Storage helper** (`storage_service.py`, 41 lines) creates org/document/page directories on demand (`os.makedirs(..., exist_ok=True)`) and raises `FileNotFoundError` on read of a missing file. **There is no "auto-healing" or file reconstruction logic** — earlier README wording overstates this.

---

## 13. Environment variables

```
GEMINI_API_KEY=...
TELEGRAM_BOT_TOKEN=...
DATABASE_URL=sqlite:///./transformo_docs.db
UPLOAD_DIR=./storage
API_BASE_URL=http://api:8000/api/v1    # bot only
```

## 14. Run

```bash
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
cd telegram_bot && pip install -r requirements.txt && python bot.py
docker compose up --build
```

---

## 15. Verified gap list — do not claim these exist

| Missing | Evidence | Target |
|---|---|---|
| Vector / semantic search | zero grep hits for embedding libs | pgvector / Chroma / Qdrant |
| Durable queue | only `BackgroundTasks` + `ThreadPoolExecutor` | RabbitMQ + Celery + DLQ (schema has `DEAD_LETTER` status + `processing_jobs.attempt`, but no worker) |
| Auth enforcement | `users table` + `role` column exist, **no** jwt/bcrypt/oauth/HTTPBearer code | JWT + bcrypt + ADMIN/USER/VIEWER |
| Search at scale | SQLite + Python loop scoring | Elasticsearch/OpenSearch |
| Object storage | `./storage` local disk paths only | S3/MinIO presigned |
| Migrations | no Alembic/Flyway; `Base.metadata.create_all` | Alembic |
| Automated tests | only `generate_test_docs.py` (sample generator) | pytest suite |
| Office docs | `SourceKind.OFFICE` enum exists, no parser | docx/xlsx parser |

## 16. Numbers you may quote

Probe threshold **>15 alnum chars/page**; OCR confidences **0.95/0.96**; rescan **4 workers**; relevance cutoff **0.05**; score cap **0.99**; Gemini fallbacks **4**; tables **7**; job `max_attempts` **3**.

## 17. Do-not-fabricate rules

- Never state a vector DB, broker, JWT login, or S3 exists.
- Never say "storage auto-heals" — say "directories are created on demand".
- Never invent accuracy or latency figures. Only the two relative claims in §12 are supported, and they are from repo docs, not benchmarks.
- Never say the users table means auth works.
- Cite file paths from §2 when explaining behaviour.
