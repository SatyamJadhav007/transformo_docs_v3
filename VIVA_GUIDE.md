# VIVA_GUIDE.md — TransformoDocs: Student PPT + Viva Playbook

> Companion file: `AI_CONTEXT.md` (feed that to any AI to regenerate these slides).
> Everything here is true of the current code. Don't say anything marked ❌ in a viva.

---

## 1. The 30-second pitch (memorise this)

"TransformoDocs is an Intelligent Document Processing platform. You upload a PDF, a scanned bill, a resume, or a photo of a visitor pass. The system reads it — native PDF text first, Tesseract OCR if it's scanned, and Gemini Vision when the text is inside a logo or stamp. It then classifies the document and pulls out structured fields — name, ID, amount, date. Everything is stored in SQLite and becomes searchable on a web dashboard and a Telegram bot, and you can ask questions in plain English and get an answer with the exact source files cited."

---

## 2. Problem statement (say it like this)

- Organisations sit on piles of PDFs/images: invoices, bills, passes, resumes.
- These are **unstructured** — you can't query them, can't filter them, can't ask questions.
- Manual data entry is slow and error-prone.
- Full OCR everywhere is wasteful: a digital PDF already has a text layer.
- So: **read smart, extract structured, then search + ask.**

## 3. Objectives

1. Ingest PDF / PNG / JPG with no manual preprocessing.
2. Extract text with a **tiered** pipeline (cheap path first, expensive AI only when needed).
3. Convert documents into typed key-value fields (not just blobs of text).
4. Let users find documents by keyword — including exact IDs like `11921`.
5. Let users ask natural-language questions with **traceable citations**.
6. Expose it on two surfaces: web dashboard + Telegram.

---

## 4. Slide-by-slide outline (10–12 slides)

| # | Slide | What to put | What to say (1 line) |
|---|---|---|---|
| 1 | Title | TransformoDocs — IDP + RAG platform | One-line pitch above |
| 2 | Problem | Pile of unstructured docs, manual entry | "Unstructured, unqueryable, manual" |
| 3 | Objectives | 6 bullets from §3 | Keep to 20 seconds |
| 4 | Architecture diagram | Paste `diagrams/` or the ASCII from `TECHNICAL_ARCHITECTURE.md` §2 | "Three clients, one FastAPI core, three engines" |
| 5 | Tech stack table | FastAPI, SQLAlchemy, SQLite, PyMuPDF, Tesseract, Gemini, vanilla JS, Telegram bot, Docker | Give **why** for each, not just names (§5) |
| 6 | Pipeline / state machine | `QUEUED → ROUTING → EXTRACTING → CLASSIFYING → PARSING → INDEXING → COMPLETED` | "Every step logged in `job_events`" |
| 7 | 3-tier OCR | Native text → Tesseract → Gemini Vision | This is your strongest technical slide |
| 8 | Data model | 7 tables: organizations, users, documents, document_text, extracted_fields, processing_jobs, job_events | "Typed fields in a relational table, not a JSON dump" |
| 9 | Search engine | Weighted scoring table + synonyms | "Deterministic scoring, exact-match friendly" |
| 10 | RAG + citations | `USED_SOURCES` manifest flow | "We cite only what the model actually used" |
| 11 | Demo | Web upload → status stream → search → ask | Screenshot/GIF as backup |
| 12 | Limitations & future work | Honest table from §8 | Honesty scores marks here |

---

## 5. "Why did you use X?" — one-line answers

- **FastAPI, not Flask/Django**: async I/O for slow OCR + LLM calls, and `StreamingResponse` gives us SSE for live status for free. Auto OpenAPI docs too.
- **SQLite, not Postgres**: single-org demo scale, zero setup, ACID. Postgres is on the roadmap, not needed to prove the concept.
- **SQLAlchemy**: typed models and `joinedload` so listing documents doesn't cause N+1 queries.
- **PyMuPDF first**: checks for a native text layer in under 100 ms — if present we skip OCR entirely. Big win on digital PDFs.
- **Tesseract**: free, offline, good enough for clean scanned body text.
- **Gemini Vision**: Tesseract breaks on stylised text — logos, badges, stamps. A vision model reads the layout like a human. We merge both outputs and de-duplicate.
- **Gemini for extraction**: it can return strict JSON (`response_mime_type application/json`), so fields land directly in our schema. Plus a regex/heuristic fallback if the API fails.
- **Model fallback chain**: `gemini-3.5-flash → 2.5-flash → flash-latest → pro-latest`, so a deprecated model name doesn't kill the pipeline.
- **SSE, not WebSockets**: status is one-directional. SSE is plain HTTP, no connection-state management.
- **Vanilla JS, no React**: zero build step, instant load, and the UI is simple enough that a framework would add cost with no benefit.
- **Telegram bot**: free distribution, works on mobile, and uploading a photo there is the fastest possible demo.
- **Docker Compose**: two services (`api`, `telegram_bot`) sharing one `storage` volume — reproducible on any machine.

---

## 6. The two questions you will definitely be asked

**Q: "Is this RAG or just keyword search?"**
A: "Retrieval is lexical with synonym expansion — we score every document and take the top ones. Then the LLM answers strictly from that context. So the *retrieval* half is deterministic keyword scoring, the *generation* half is RAG. Dense embeddings are the next step; we chose scoring first because exact IDs like a visitor number must not be lost, and pure vector search is bad at exact strings."

**Q: "What's genuinely novel in your work?"**
Pick two, never more:
1. **Tiered OCR with cost-aware routing** — we don't OCR what doesn't need OCR, and we escalate to a vision model only for stylised graphics.
2. **Citation filtering via `USED_SOURCES`** — the model must declare which files it used; we strip everything else, so "sources" in the UI are real, not just "everything we retrieved".

---

## 7. Demo script (2 minutes, rehearse it)

1. Open dashboard → **Seed samples** (`/documents/seed-samples`) so you're not waiting on uploads.
2. Upload one scanned visitor pass → point at the live status strip changing stages (SSE).
3. Open the document → show the **field inspector**: Visitor ID, name, mobile, date. Say "these are rows in `extracted_fields`, not a text blob."
4. Search `hospital` → show the synonym expansion pulling a `HOSPITAL_BILL` even though the word "hospital" may only appear in the type.
5. Search an exact ID (`11921`) → show it ranks first — that's the deterministic path.
6. Ask: "What are the entrance IDs for all visitor passes?" → answer appears with **source chips**.
7. Switch to Telegram → send a photo → it appears in the dashboard. End there.

---

## 8. Limitations — say them before the examiner does

| Limitation | Your line |
|---|---|
| No vector search | "Lexical + synonyms today; embeddings are the roadmap." |
| `BackgroundTasks`, not a real queue | "In-process threads. Crash the worker and the job is lost — that's why Celery/RabbitMQ is next." |
| SQLite | "Fine at demo scale; PostgreSQL for concurrency." |
| No auth **enforced** | "`users` and `organizations` tables with a `role` column already exist, but there is no login endpoint or JWT — means the schema is ready, the enforcement isn't built." |
| Local disk storage | "Directories are created on demand; S3/MinIO with presigned URLs for production." |
| No automated tests | "Manual + sample-corpus verification. Pytest suite is planned." |
| LLM dependency | "Gemini outage degrades to heuristic regex extraction, not a hard failure." |
| OCR confidence varies | "Vision tier improves recall but isn't guaranteed — we store `ocr_mean_confidence` per document." |

**Never claim**: vector DB, message broker, JWT login, S3, "99% accuracy", user counts.

---

## 9. Numbers you may quote (and only these)

- Native PDF probe: **> 15 alphanumeric chars per page** → treated as native text, OCR bypassed.
- Parallel rescan: **4 worker threads**, repo documentation reports **~75% faster** multi-file rescan.
- Payload slimming: repo documentation reports **> 50% smaller** JSON responses (verified in code: `structured_data` keeps only `doc_type`, `doc_type_confidence`, `summary`).
- Search cutoff: normalised results below **0.05** are dropped; score clamped at **0.99**.
- Gemini model fallbacks: **4** candidates.
- Database tables: **7**. Job retry ceiling: **3** attempts.
- OCR confidence assigned by the vision tier: **0.95 / 0.96**.

Attribution matters: say "in our testing / per our docs", never present these as benchmarked.

---

## 10. Division of work (if asked who did what)

Rephrase honestly for your team. Structural split that matches the code:
- Ingestion + pipeline / state machine (`document_processor.py`, `ocr_service.py`)
- Extraction + RAG (`llm_service.py`, prompt design, `USED_SOURCES`)
- Search engine + scoring (`search_service.py`)
- Frontend SPA (`frontend/`)
- Telegram bot + Docker/deployment (`telegram_bot/`, `docker-compose.yml`)

---

## 11. Rapid-fire viva answers

- **What is IDP?** Turning documents into structured, queryable data automatically.
- **What is RAG?** Retrieve relevant context, then let the LLM answer only from it.
- **Why store `sha256`?** Duplicate detection and integrity — same file re-uploaded is identifiable.
- **Why `org_id` if there's no auth?** "The `organizations` and `users` tables already exist with a `role` column, and every document is scoped by `org_id`. We seeded a default org. Authentication — login, hashing, RBAC enforcement — is the piece we haven't built."
- **Why log `job_events`?** Auditability — you can replay exactly what happened to any document, which is how we debugged the pipeline.
- **Why `extractor` column?** So you can tell whether a field came from the LLM or the heuristic fallback — critical when debugging bad extractions.
- **How do you handle a 50 MB PDF?** MIME + size validation on upload, page count recorded, native-text path avoids OCR cost. (Be honest: no streaming ingestion yet.)
- **What breaks first at scale?** SQLite write contention and in-process `BackgroundTasks`. Both are named in the roadmap.
- **Why not Elasticsearch?** Overkill for one SQLite file; the scoring function is ~100 lines and fully controllable.

---

## 12. Closing line

"TransformoDocs proves the full loop — messy document in, structured data out, searchable and answerable, with citations you can verify. The gaps are deliberate: we built the working vertical slice first, and each remaining gap has a named replacement."
