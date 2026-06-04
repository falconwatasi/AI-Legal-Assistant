# ⚖️ Legal Document Intelligence System

> **Pearson Specter Litt — Document Understanding, Grounded Drafting & Improvement from Edits**

A production-grade AI system that ingests messy legal documents (scanned PDFs, noisy images, handwritten notes), extracts structured information, retrieves grounded evidence, generates Internal Case Memos, and **improves automatically** from operator edits over time.

---

## 📋 Table of Contents

1. [What This System Does](#-what-this-system-does)
2. [System Architecture](#-system-architecture)
3. [Tech Stack](#-tech-stack)
4. [Prerequisites](#-prerequisites)
5. [Step-by-Step Setup (Local)](#-step-by-step-setup-local)
6. [Running the Project](#-running-the-project)
7. [How to Use the Application](#-how-to-use-the-application)
8. [Improvement Loop](#-improvement-loop)
9. [API Reference](#-api-reference)
10. [Project Structure](#-project-structure)
11. [Environment Variables](#-environment-variables)
---

## 🧠 What This System Does

This system is a full-stack AI pipeline for legal document intelligence. Here is the **complete user journey**:

```
1. Upload a legal document (PDF, scanned image, handwritten notes)
         ↓
2. System automatically extracts text via OCR (PyMuPDF + Tesseract)
         ↓
3. Text is chunked into legal-aware segments and stored in ChromaDB
         ↓
4. Operator requests an Internal Case Memo for that document
         ↓
5. LangGraph retrieves grounded evidence (EVD-XXX citations)
         ↓
6. Gemini 1.5 Flash generates a structured legal memo with mandatory citations
         ↓
7. Operator reviews the draft and submits corrections/edits
         ↓
8. Edit Analyzer diffs the changes and extracts improvement patterns via LLM
         ↓
9. Patterns are stored in SQLite and injected into future drafts automatically
         ↓
10. The system gets measurably better with each operator edit
```

---

## 🏗 System Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    Browser (React + Vite)                    │
│          http://localhost:5173                                │
└───────────────────────┬──────────────────────────────────────┘
                        │ HTTP (Axios)
                        ▼
┌──────────────────────────────────────────────────────────────┐
│               FastAPI Backend  (port 8000)                   │
│                                                              │
│  POST /api/documents/upload  → Background processing job    │
│  POST /api/drafts/generate   → LangGraph draft generation   │
│  POST /api/edits/submit      → Edit analysis + patterns     │
│  GET  /api/edits/metrics     → Improvement dashboard        │
│  GET  /api/health            → System status                │
│                                                              │
│  ┌─────────────────┐   ┌──────────────────────────────────┐ │
│  │   LangGraph     │   │          Services Layer          │ │
│  │                 │   │                                  │ │
│  │ document_graph  │   │  document_processor  (OCR)       │ │
│  │ draft_graph     │   │  chunker             (split)     │ │
│  └────────┬────────┘   │  vector_store        (embed)     │ │
│           │            │  retriever           (search)    │ │
│           └────────────│  draft_generator     (LLM)       │ │
│                        │  edit_analyzer       (diff+LLM)  │ │
│                        │  improvement_engine  (patterns)  │ │
│                        └──────────────────────────────────┘ │
│                                                              │
│  ┌──────────────────────┐  ┌──────────────────────────────┐ │
│  │  SQLite (aiosqlite)  │  │  ChromaDB (vector store)     │ │
│  │  data/app.db         │  │  data/chroma_db/             │ │
│  │  · documents         │  │  · text embeddings           │ │
│  │  · drafts            │  │  · sentence-transformers     │ │
│  │  · edits             │  │    (models/gemini-embedding-001)        │ │
│  │  · patterns          │  └──────────────────────────────┘ │
│  │  · jobs              │                                    │
│  └──────────────────────┘                                    │
└──────────────────────────────────────────────────────────────┘
```

---

## 🛠 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | React 19, Vite, React Router | Dark-theme operator UI |
| **HTTP Client** | Axios | API communication |
| **UI Icons** | Lucide React | Icons |
| **Backend** | FastAPI, Uvicorn | REST API server |
| **Orchestration** | LangGraph, LangChain | Stateful AI workflows |
| **LLM** | Google Gemini 2.5 Flash Lite | Memo generation & edit analysis |
| **OCR** | PyMuPDF, Tesseract, OpenCV | Text extraction from documents |
| **Embeddings** | Google gemini-embedding-001 | Semantic vector search |
| **Vector DB** | ChromaDB | Embedding storage & retrieval |
| **Database** | SQLite + aiosqlite | Documents, drafts, patterns |
| **Validation** | Pydantic v2 | Request/response schemas |
| **Logging** | structlog | Structured JSON logs |
| **Testing** | pytest, pytest-asyncio | Full test suite |
| **Container** | Docker, Docker Compose | Deployment |

---

## ✅ Prerequisites

You need the following installed before running the project:

### 1. Python 3.11+

Download from [python.org](https://python.org/downloads). Verify:
```bash
python --version
# Expected: Python 3.11.x or 3.12.x
```

### 2. Node.js 20+

Download from [nodejs.org](https://nodejs.org). Verify:
```bash
node --version
# Expected: v20.x.x or higher
npm --version
# Expected: 10.x.x or higher
```

### 3. Tesseract OCR *(required for scanned/image PDFs)*

**Windows:**
1. Download installer from: https://github.com/UB-Mannheim/tesseract/wiki
2. Run the installer (default path: `C:\Program Files\Tesseract-OCR`)
3. Add to PATH:
   - Open **System Properties** → **Environment Variables**
   - Under **System Variables**, find `Path` → click **Edit**
   - Add: `C:\Program Files\Tesseract-OCR`
4. Verify: `tesseract --version`

**Linux:**
```bash
sudo apt-get install tesseract-ocr
```

**macOS:**
```bash
brew install tesseract
```

> **Note:** Tesseract is optional. Text-native PDFs are processed with PyMuPDF and do not require it.

### 4. Google Generative AI API Key

1. Go to [aistudio.google.com](https://aistudio.google.com)
2. Sign in with your Google account
3. Click **Get API key** → **Create API key**
4. Copy the key — you'll need it in Step 2 below

> **Note:** The Gemini API has a free tier with generous limits. No billing required to get started.

---

## Step-by-Step Setup (Local)

### Step 1 — Get the project

Open a terminal in the project directory:
```bash
cd folder-name
```

### Step 2 — Configure environment variables

```bash
# Copy the template to the root directory
copy .env.example .env
```

Now open `.env` in any text editor and set your Google API key:
```env
GOOGLE_API_KEY=your-actual-google-api-key-here
```

All other values have working defaults and don't need to be changed for local development.

### Step 3 — Set up the Python backend

```bash
# Navigate to backend
cd backend

# Create a virtual environment
python -m venv venv

# Activate it (Windows)
venv\Scripts\activate

# Activate it (Linux/Mac)
# source venv/bin/activate

# Install all Python dependencies
pip install -r requirements.txt
```

> ⏳ First install takes 3–5 minutes — it downloads PyTorch models for sentence-transformers.

### Step 4 — Set up the React frontend

Open a **second terminal window**, then:

```bash
cd frontend

# Install Node.js packages
npm install
```

### Step 5 — (Optional) Generate sample legal documents

If you want pre-built test documents to try the system right away:

```bash
# From the project root (AI Project/)
python sample_data/generate_samples.py
```

This creates synthetic legal documents (lease agreements, case notes, contracts) in `sample_data/`.

---

## ▶️ Running the Project

You need **two terminals** running simultaneously.

### Terminal 1 — Start the Backend

```bash
cd backend

# Activate virtual environment (if not already active)
venv\Scripts\activate

# Start the FastAPI server
python main.py
```

**Expected output:**
```
INFO  app_starting env=development
INFO  database_ready
INFO  embedding_model_ready
INFO  app_ready host=0.0.0.0 port=8000
INFO  Application startup complete.
```

✅ Backend is live at: **http://localhost:8000**
✅ Interactive API docs: **http://localhost:8000/docs**
✅ ReDoc docs: **http://localhost:8000/redoc**

---

### Terminal 2 — Start the Frontend

```bash
cd frontend

npm run dev
```

**Expected output:**
```
  VITE v8.x  ready in 300ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: http://192.168.x.x:5173/
```

✅ Frontend is live at: **http://localhost:5173**

---

## 🖥 How to Use the Application

Open **http://localhost:5173** in your browser. The UI has four main sections:

### 1. Upload a Document

- Navigate to the **Documents** page
- Drag and drop or click to upload a PDF or image file
- The system immediately kicks off a **background processing job**:
  - Text extraction (PyMuPDF for native PDFs, Tesseract for scans)
  - Legal-aware chunking (1000 tokens, 200 overlap)
  - Embedding and indexing in ChromaDB
- Monitor job status on the same page — it will show `pending → processing → completed`

### 2. Generate an Internal Case Memo

- Navigate to the **Drafts** page
- Select a processed document from the list
- Click **Generate Case Memo**
- The LangGraph `draft_graph` workflow runs:
  1. Retrieves top-K evidence chunks (EVD-001, EVD-002, …)
  2. Sends grounded prompt to AI Model
  3. Returns a structured memo with mandatory citations

### 3. Review and Edit the Draft

- Read through the generated Internal Case Memo
- Make any corrections, additions, or removals directly in the **editor**
- When done, click **Save & Analyze**
- Behind the scenes:
  - `edit_analyzer` computes a diff between original and edited text
  - LLM classifies the type of edit and extracts an improvement rule
  - `improvement_engine` stores the pattern in SQLite

### 4. Monitor the Improvement Dashboard

- Navigate to the **Improvements** page
- View all **learned patterns** the system has extracted from your edits
- See metrics: total edits, patterns extracted, improvement percentage
- You can **deprecate** patterns that are no longer relevant

---

## 🔄 Improvement Loop

The core differentiator: **the system gets better with each operator edit.**

```
Operator edits draft
        │
        ▼
Edit Analyzer
  · computes unified diff (difflib)
  · classifies edits via LLM (addition / deletion / rewrite)
  · extracts a reusable instruction rule
        │
        ▼
Improvement Engine
  · stores pattern in SQLite with deduplication
  · tracks usage frequency and effectiveness
        │
        ▼
Next draft generation
  · fetches all active patterns
  · injects them into the system prompt
        │
        ▼
Fewer edits needed over time
  · system tracks improvement_percentage metric
```

**Example patterns the system can learn:**
- `"Always extract and include security deposit amounts in the timeline"`
- `"Never speculate on intent; only state documented facts"`
- `"Include 30-day termination notice requirement in recommended next steps"`
- `"Cite the exact clause number when referencing contractual obligations"`

---

## API Reference

All endpoints are prefixed with `/api`. Interactive docs: **http://localhost:8000/docs**

### Documents

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/documents/upload` | Upload a document file; triggers background processing |
| `GET` | `/api/documents` | List all uploaded documents |
| `GET` | `/api/documents/{id}` | Get a document with its extracted content |
| `DELETE` | `/api/documents/{id}` | Delete a document and its embeddings |

### Drafts

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/drafts/generate` | Generate an Internal Case Memo from a document |
| `GET` | `/api/drafts` | List all generated drafts |
| `GET` | `/api/drafts/{id}` | Get a specific draft with evidence citations |

### Edits & Improvement

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/edits/submit` | Submit an operator edit for analysis |
| `GET` | `/api/edits/patterns` | List all learned improvement patterns |
| `DELETE` | `/api/edits/patterns/{id}` | Deprecate a specific pattern |
| `GET` | `/api/edits/metrics` | Get improvement dashboard statistics |

### Jobs & Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/jobs/{id}` | Poll a background job for status (`pending/processing/completed/failed`) |
| `GET` | `/api/health` | System health check (DB, ChromaDB, embedding model) |

---

## Project Structure

```
AI Project/
│
├── .env.example                   # Environment variable template
├── .env                           # Your local config (gitignored)
├── Dockerfile                     # Backend container definition
├── docker-compose.yml             # Full-stack orchestration
├── implementation_plan.md         # Original design document
│
├── backend/
│   ├── main.py                    # FastAPI app entry point (lifespan, CORS, middleware)
│   ├── config.py                  # Pydantic Settings — all env vars
│   ├── requirements.txt           # Python dependencies
│   ├── pytest.ini                 # Test configuration
│   │
│   ├── api/                       # FastAPI route handlers
│   │   ├── documents.py           # Upload, list, get, delete documents
│   │   ├── drafts.py              # Generate and retrieve drafts
│   │   ├── edits.py               # Submit edits, manage patterns, metrics
│   │   ├── health.py              # /api/health endpoint
│   │   └── router.py              # Aggregates all routers + job endpoints
│   │
│   ├── core/                      # Cross-cutting infrastructure
│   │   ├── logging.py             # Structured JSON logging (structlog)
│   │   ├── exceptions.py          # Custom exception hierarchy (AppError)
│   │   └── middleware.py          # Request logging, global error handler
│   │
│   ├── models/
│   │   ├── database.py            # SQLite schema + async queries (aiosqlite)
│   │   └── schemas.py             # Pydantic request/response models
│   │
│   ├── services/                  # Core AI/processing services
│   │   ├── document_processor.py  # OCR + text extraction pipeline
│   │   ├── chunker.py             # Legal-aware text chunking
│   │   ├── vector_store.py        # ChromaDB operations + embedding model
│   │   ├── retriever.py           # Multi-stage evidence retrieval (EVD-XXX)
│   │   ├── draft_generator.py     # LLM-based memo generation with patterns
│   │   ├── edit_analyzer.py       # Diff computation + LLM pattern extraction
│   │   ├── improvement_engine.py  # Pattern storage, deduplication, lifecycle
│   │   └── job_manager.py         # Background job tracking (in-memory)
│   │
│   ├── graphs/                    # LangGraph orchestration
│   │   ├── state.py               # TypedDict state schemas for each graph
│   │   ├── nodes.py               # Node functions (each workflow step)
│   │   ├── document_graph.py      # OCR → chunk → embed workflow
│   │   └── draft_graph.py         # retrieve → generate → validate workflow
│   │
│   ├── tests/                     # Full test suite
│   │   ├── conftest.py            # Shared fixtures (test DB, mock services)
│   │   ├── test_api.py
│   │   ├── test_chunker.py
│   │   ├── test_document_processor.py
│   │   ├── test_draft_generator.py
│   │   ├── test_edit_analyzer.py
│   │   ├── test_graphs.py
│   │   └── test_retriever.py
│   │
│   └── data/                      # Runtime data (gitignored, auto-created)
│       ├── uploads/               # Uploaded document files
│       ├── chroma_db/             # ChromaDB vector embeddings
│       └── app.db                 # SQLite database
│
├── frontend/
│   ├── index.html                 # App shell
│   ├── vite.config.js             # Vite config — proxies /api → localhost:8000
│   ├── package.json
│   └── src/
│       ├── main.jsx               # React entry point
│       ├── App.jsx                # Router setup (React Router v7)
│       ├── index.css              # Design system — dark theme, CSS variables
│       ├── App.css                # App-level styles
│       ├── api/
│       │   └── client.js          # Axios instance with base URL config
│       ├── components/            # Reusable UI components
│       └── pages/                 # Route-level page components
│
└── sample_data/
    ├── generate_samples.py        # Script to create synthetic legal docs
    ├── sample_lease_agreement.txt
    ├── sample_contract.txt
    ├── sample_case_notes.txt
    └── README.md
```

---

## ⚙️ Environment Variables

All variables go in `backend/.env` (for local) or `.env` (for Docker).

| Variable | Default | Description |
|----------|---------|-------------|
| `GOOGLE_API_KEY` | *(required)* | Your Google Generative AI API key |
| `LLM_MODEL` | `gemini-2.5-flash-lite` | AI model to use (`gemini-2.5-flash`, `gemini-3.1-flash-lite`, `gemini-2.5-pro`, other providers if configured) |
| `APP_ENV` | `development` | `development` or `production` |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `DEBUG` | `true` | Enables Uvicorn hot-reload |
| `UPLOAD_DIR` | `./data/uploads` | Where uploaded files are stored |
| `CHROMA_DB_PATH` | `./data/chroma_db` | ChromaDB persistence directory |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/app.db` | SQLite connection string |
| `LLM_TEMPERATURE` | `0.2` | LLM creativity (lower = more factual) |
| `LLM_MAX_TOKENS` | `4096` | Maximum tokens per LLM response |
| `EMBEDDING_MODEL` | `models/gemini-embedding-001` | Google embedding model |
| `CHUNK_SIZE` | `1000` | Characters per text chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between adjacent chunks |
| `RETRIEVAL_TOP_K` | `5` | Final evidence chunks returned |
| `RETRIEVAL_CANDIDATES` | `20` | Candidates before re-ranking |
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `8000` | Server port |

---