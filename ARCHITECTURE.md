# Architecture — Legal Document Intelligence System

## Overview

This document describes the technical architecture of the Pearson Specter Litt
Legal Document Intelligence System — a production-grade AI pipeline for
processing legal documents, generating grounded memos, and learning from
operator feedback.

---

## System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                     BROWSER CLIENT (React + Vite)                    │
│  Dashboard │ Documents │ Draft Viewer │ Edit Editor │ Improvements   │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ HTTP (axios, /api/*)
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       FASTAPI BACKEND (port 8000)                    │
│                                                                       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │documents │  │ drafts   │  │  edits   │  │  health  │            │
│  │   .py    │  │   .py    │  │   .py    │  │   .py    │            │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └──────────┘            │
│       │              │              │                                  │
│       │    ┌─────────┘              │                                  │
│       ▼    ▼                        ▼                                  │
│  ┌──────────────────┐  ┌──────────────────────┐                       │
│  │  document_graph  │  │    edit_analyzer      │                       │
│  │  (LangGraph)     │  │    improvement_engine │                       │
│  └────────┬─────────┘  └──────────────────────┘                       │
│           │                                                            │
│  ┌────────▼─────────┐                                                  │
│  │   draft_graph    │                                                  │
│  │  (LangGraph)     │                                                  │
│  └────────┬─────────┘                                                  │
│           │                                                            │
│  ┌────────▼──────────────────────────────────────┐                     │
│  │              SERVICES LAYER                    │                     │
│  │  document_processor │ chunker │ vector_store  │                     │
│  │  retriever          │ draft_generator          │                     │
│  └───────────────────────────────────────────────┘                     │
└──────────────────────────────────────────────────────────────────────┘
                           │
         ┌─────────────────┼──────────────────┐
         ▼                 ▼                  ▼
   ┌──────────┐    ┌──────────────┐    ┌──────────────┐
   │  SQLite  │    │   ChromaDB   │    │  File System │
   │  app.db  │    │ (persistent) │    │   uploads/   │
   └──────────┘    └──────────────┘    └──────────────┘
```

---

## Component Descriptions

### 1. FastAPI Backend (`backend/main.py`)

**Responsibilities:**
- Application factory with lifespan (startup DB init, embedding model warm-up)
- CORS middleware allowing React dev server
- Request logging middleware with correlation IDs and timing
- Exception handlers for `AppError` hierarchy (returns structured JSON)
- Mounts all sub-routers under `/api` prefix

**Design decisions:**
- Single-process asyncio — no worker pool needed at this scale
- `lifespan` context manager ensures clean startup/shutdown
- Exception handlers return consistent `{error, message, detail}` JSON

---

### 2. Document Processing Pipeline (`services/document_processor.py`)

**Strategy: Hybrid extraction**

```
PDF input → PyMuPDF text extraction
              │
              ├─ Text found (>50 chars/page)? → Use text directly (conf: 0.95)
              │
              └─ Sparse/empty?
                    │
                    ▼
                Convert page to image (300 DPI)
                    │
                    ▼
                Preprocess: grayscale → enhance contrast → sharpen → binarize
                    │
                    ▼
                Tesseract OCR (LSTM engine)
                    │
                    ▼
                Mark low-confidence words: [UNCLEAR:xxx] / [LOW_CONF:xxx]

Image input → Upscale to 2000px if needed → same preprocess → OCR
```

**Structured field extraction (regex-based):**
- Document type classification (lease, contract, court_document, etc.)
- Party names (Landlord/Tenant/Plaintiff/Defendant patterns)
- Dates (full, numeric, ISO formats) with surrounding context
- Case/reference numbers (Case No., File No., Docket No.)
- Key clauses (numbered/titled sections)

---

### 3. Chunking (`services/chunker.py`)

**Algorithm:**
1. Split by page markers (`--- Page N ---`) to get page-level sections
2. Within each section, split by paragraph (`\n\n`)
3. If a paragraph causes the chunk to exceed `chunk_size` tokens: save current, start new with `chunk_overlap` token prefix
4. If individual paragraphs are too long: sentence-boundary splitting

**Parameters (configurable):**
- `chunk_size`: 1000 tokens (~4000 chars)
- `chunk_overlap`: 200 tokens (preserves context across chunk boundaries)

**Each chunk carries:**
- `id` (UUID), `document_id`, `chunk_index`, `content`
- `page_number`, `section`, `token_count`, `metadata`

---

### 4. Vector Store (`services/vector_store.py`)

**Technology:** ChromaDB persistent client with cosine similarity

**Embedding model:** `models/gemini-embedding-001` (sentence-transformers)
- 384-dimensional embeddings
- Runs locally, no API dependency
- ~22MB model, fast inference

**Indexing:**
- Batched upserts (100 chunks/batch)
- Metadata stored: `document_id`, `chunk_index`, `page_number`, `section`
- Single collection: `legal_documents`

**Filtering:**
- Supports `document_id` filter for per-document retrieval
- `$eq` for single document, `$in` for multi-document queries

---

### 5. Retriever (`services/retriever.py`)

**Multi-stage pipeline:**

```
Query text
    │
    ▼
[Stage 1] Semantic search → top-20 candidates from ChromaDB
    │
    ▼
[Stage 2] Score filtering → keep score > 0.3 (fallback: keep all)
    │
    ▼
[Stage 3] Sort by score → take top-K (default: 5)
    │
    ▼
[Stage 4] Enrich → fetch document filenames from SQLite
    │
    ▼
[Stage 5] Package → assign EVD-001, EVD-002… IDs sequentially
```

**Evidence item fields:**
- `evidence_id` (EVD-XXX), `document_id`, `document_name`
- `page_number`, `chunk_text`, `relevance_score`, `section`, `chunk_id`

---

### 6. Draft Generator (`services/draft_generator.py`)

**Prompt engineering:**
- **System prompt**: Enforces grounding ("Only state facts from evidence"), injects active learned patterns
- **User prompt**: Fills memo template with evidence context and optional focus query
- **Temperature**: 0.2 (factual, consistent output)

**Citation enforcement:**
- Every section instructed to cite with `[EVD-XXX]`
- Post-generation validation: find all `[EVD-XXX]` in content, check against evidence IDs
- Invalid citations are marked `[EVD-XXX][INVALID]` in the output

**Retry logic** (via LangGraph):
- If `[INVALID]` citations found → retry generation once
- After 1 retry → accept and flag

---

### 7. Edit Analyzer (`services/edit_analyzer.py`)

**Pipeline:**

```
Original draft + Edited draft
    │
    ▼
difflib.unified_diff → diff_text, added_lines, deleted_lines, edit_distance
    │
    ├─ edit_distance < 10? → trivial, skip LLM
    │
    └─ else:
         │
         ▼
         LLM classification (GPT-4o-mini, temp=0.1)
         Input: diff_text (max 3000 chars)
         Output: JSON {edit_categories[], patterns[]}
              │
              ├─ JSON parse success → return categories + patterns
              └─ JSON parse fails → heuristic fallback (addition/deletion counts)
```

**Edit categories:** `factual_correction`, `structural_change`, `tone_adjustment`, `addition`, `deletion`, `citation_fix`

---

### 8. Improvement Engine (`services/improvement_engine.py`)

**Pattern storage:**
- Stored in SQLite `learned_patterns` table
- Deduplication: same instruction → increment confidence of existing pattern
- Initial confidence: 0.5
- Confidence increases by 0.1 on each reuse, 0.05 on each helpful application

**Pattern lifecycle:**
- `active` → applied to all new drafts
- `deprecated` → excluded from generation (operator can deprecate via UI)

**Metrics tracked:**
- `times_applied`: how many drafts used this pattern
- `times_helpful`: how many times edit distance reduced after applying
- `improvement_percentage`: `(1 - avg_recent_edit_distance / avg_early_edit_distance) × 100`

---

### 9. LangGraph Workflows

#### Document Processing Graph

```
START
  │
  ▼
detect_file_type      → sets file_type in state
  │
  ▼
extract_text          → runs document_processor, sets raw_text/cleaned_text/structured_fields
  │
  ▼
chunk_and_index       → runs chunker + vector_store.index_chunks
  │
  ▼
finalize              → sets processing_status = "completed"
  │
  ▼
END
```

**Error handling:** Each node catches exceptions, appends to `state["errors"]`, sets appropriate `processing_status`. Graph always reaches END.

#### Draft Generation Graph

```
START
  │
  ▼
load_patterns         → fetches active patterns from SQLite
  │
  ▼
retrieve_evidence     → semantic search via retriever
  │
  ▼
validate_evidence     ─── no evidence? ──→ END (insufficient_evidence)
  │                                          (draft_content stays empty)
  ▼
generate_draft        → LLM generation with evidence + patterns
  │
  ▼
validate_citations    ─── [INVALID] found AND retry < 1? ──→ generate_draft (retry)
  │
  ▼
END (completed)
```

---

### 10. SQLite Database Schema

```sql
documents         -- uploaded files + extracted content
document_chunks   -- text chunks with page/section metadata
drafts            -- generated memos with evidence + citations JSON
operator_edits    -- edit pairs (original, edited) + analysis
learned_patterns  -- reusable instructions extracted from edits
processing_jobs   -- background job status tracking
```

**Relationships:**
- `document_chunks.document_id` → `documents.id` (CASCADE DELETE)
- `operator_edits.draft_id` → `drafts.id` (CASCADE DELETE)
- `learned_patterns.source_edit_id` → `operator_edits.id` (SET NULL)

---

## Data Flow (End-to-End)

```
1. User uploads PDF via React UI
   │
   ▼
2. FastAPI saves file to disk, creates DB record (status=pending)
   creates job record, starts background task
   │
   ▼
3. Background: document_graph runs
   - extract_text: PyMuPDF or OCR
   - chunk_and_index: ChromaDB
   - DB updated: status=processed, raw_text, structured_fields, chunks
   │
   ▼
4. User selects document(s) → Generate Draft
   │
   ▼
5. draft_graph runs
   - load_patterns: fetch active learned patterns
   - retrieve_evidence: top-5 relevant chunks from ChromaDB
   - generate_draft: GPT-4o-mini with evidence + patterns in context
   - validate_citations: ensure [EVD-XXX] IDs are valid
   │
   ▼
6. Draft saved to DB, returned to UI with evidence appendix
   │
   ▼
7. Operator reviews, edits draft text in DraftEditor
   │
   ▼
8. Submit edit → edit_analyzer pipeline
   - compute diff (difflib)
   - classify edits (LLM)
   - extract patterns (LLM)
   - store patterns in SQLite
   │
   ▼
9. Next draft generation: patterns injected into system prompt
   → fewer corrections needed → improvement_percentage increases
```

---

## Assumptions & Tradeoffs

| Decision | Rationale |
|----------|-----------|
| SQLite over PostgreSQL | Zero-config, sufficient for single-node; easy to swap |
| ChromaDB embedded | No infra overhead; persistent on disk; easy Docker volume mount |
| `models/gemini-embedding-001` | Fast local embeddings; no API cost; 22MB; good enough quality |
| `gpt-4o-mini` | Best cost/quality ratio for legal drafting at temperature 0.2 |
| asyncio task queue over Redis | Simpler for this scale; upgrade path clear if needed |
| In-process background jobs | No Celery/Redis dependency; fine for single-instance deployment |
| Regex field extraction first | Fast, deterministic, no LLM cost for common patterns |
| LLM fallback for edit analysis | Regex can't understand semantic meaning of edits |
| Single ChromaDB collection | Simpler queries; use `document_id` metadata filter for isolation |
| Confidence scoring on OCR | Flag low-quality extractions for operator review |

---

## Performance Characteristics

| Operation | Typical Duration |
|-----------|-----------------|
| PDF text extraction (10 pages) | < 1 second |
| OCR per page (300 DPI) | 2–5 seconds |
| Embedding 50 chunks | ~0.5 seconds |
| Semantic search (top-20) | < 100ms |
| Draft generation (GPT-4o-mini) | 5–15 seconds |
| Edit analysis (LLM) | 3–8 seconds |

---

## Security Considerations

- **API keys**: Loaded via environment variables only, never hardcoded
- **File uploads**: Extension whitelist enforced (`{.pdf, .png, .jpg, .jpeg, .tiff, .bmp}`)
- **File storage**: Stored with UUID filename (prevents path traversal)
- **Database**: SQLite with WAL mode and foreign keys enabled
- **CORS**: Restricted to localhost origins in development (configure for production)
- **Non-root Docker**: App runs as `appuser` in containers
