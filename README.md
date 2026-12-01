# Citewell

Citewell lets you upload a document (PDF, DOCX or TXT), ask questions about it using retrieval-augmented generation (RAG), summarize it, and translate answers into Nepali.

> **Status: early prototype.** Answers do not yet include citations, and the vector store is in-memory (data is lost on restart). See [ENHANCEMENT_ROADMAP.md](ENHANCEMENT_ROADMAP.md) for the plan and [PROJECT_ANALYSIS.md](PROJECT_ANALYSIS.md) for the audit.

## Stack

- Backend: FastAPI, ChromaDB (in-memory, default embedder), LangChain text splitters, pypdf, python-docx, Google Gemini (`gemini-3.5-flash-lite`)
- Frontend: React 19, TypeScript, Vite, Tailwind CSS 4, Axios

## Setup

Requirements: Python 3.10+, Node.js 18+, a Gemini API key.

```bash
cp .env.example .env          # then put your key in .env (never commit it)
python -m venv .venv && source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
uvicorn backend.main:app --reload --port 8000      # run from the project root
```

```bash
cd frontend
cp .env.example .env          # optional: change VITE_API_URL
npm install
npm run dev                   # http://localhost:5173
```

API docs: http://127.0.0.1:8000/docs

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | required | Gemini API key |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Model name |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed origins |
| `MAX_UPLOAD_MB` | `10` | Upload size limit |
| `MAX_SUMMARY_CHARS` | `100000` | Longest document `/summarize` accepts |
| `VITE_API_URL` (frontend) | `http://127.0.0.1:8000` | Backend URL |

## API

| Endpoint | Form fields | Returns |
|---|---|---|
| `POST /upload` | `file` | `doc_id`, `filename`, `chunks_created`, `word_count` |
| `POST /ask` | `doc_id`, `question`, `k` (1-10, default 3) | `answer` |
| `POST /summarize` | `doc_id` | `summary` |
| `POST /translate` | `text` | `nepali_translation` |
| `GET /health` | - | `status` |

Each upload gets its own `doc_id`; questions only search that document. Errors return JSON `{"detail": "..."}` with 4xx codes for bad input (415 wrong type, 413 too large, 422 unreadable/empty) and 502 when the model call fails.

## Tests

```bash
pytest            # backend; the LLM is faked, no key or network needed
cd frontend && npm run lint && npx tsc -b
```

## Known limitations

- In-memory storage: documents disappear when the server restarts.
- Scanned/image-only PDFs are rejected (no OCR).
- Summaries are single-pass and limited by `MAX_SUMMARY_CHARS`.
- No authentication or rate limiting yet.
- Answers show no sources yet.

## License

No license file is included yet.
