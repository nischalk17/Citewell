# Citewell

Citewell lets you upload a document (PDF, DOCX or TXT), ask questions about it using retrieval-augmented generation (RAG), summarize it, and translate answers into Nepali.

> **Status: early prototype.** Answers carry numbered, page-aware source citations, an abstention gate and optional claim verification; none of these has been evaluated on a labelled dataset yet. See [ENHANCEMENT_ROADMAP.md](ENHANCEMENT_ROADMAP.md) for the plan and [PROJECT_ANALYSIS.md](PROJECT_ANALYSIS.md) for the audit.

<p align="center">
  <img src="docs/images/home.png" alt="Citewell home screen, light theme" width="49%">
  <img src="docs/images/home-dark.png" alt="Citewell home screen, dark theme" width="49%">
</p>

## Screenshots

Captured from the running app on the public NIST AI RMF 1.0 report (48 pages). The answer is a real model response.

| | |
|---|---|
| ![Verified answer with page-level sources](docs/images/03-answer-verified.png) | ![Abstention](docs/images/04-abstention.png) |
| Cited answer, claim check and sources (page and relevance) | Question the document does not answer: the model declines |

![Map-reduce summary](docs/images/05-summary.png)

Dark theme: [answer](docs/images/03-answer-verified-dark.png), [abstention](docs/images/04-abstention-dark.png), [summary](docs/images/05-summary-dark.png).

## Stack

- Backend: FastAPI, ChromaDB (persistent, cosine similarity), pydantic-settings, LangChain text splitters, pypdf, python-docx, Google Gemini (`gemini-3.5-flash-lite`)
- Frontend: React 19, TypeScript, Vite, Tailwind CSS 4, Axios, Vitest + Testing Library

## Layout

```
backend/
  config.py      settings (env / .env)          llm.py        LLM interface + Gemini (retry)
  embedding.py   Embedder interface + default   retrieval.py  persistent vector store, per-doc scoping
  ingestion.py   parse -> chunk -> store        prompts.py    prompt building + delimiter hardening
  security.py    API-key check, rate limiter    api.py        routes and error mapping (create_app)
  verification.py claim checks (LLM judge)      summarize.py  map-reduce summaries + on-disk cache
  main.py        `app = create_app()`           tests/        offline tests (fake LLM + fake embedder)
frontend/src/
  api.ts  hooks/useDocumentSession.ts  components/*
```

## Setup

Requirements: Python 3.10+, Node.js 18+, a Gemini API key.

```bash
cp .env.example .env          # then put your key in .env (never commit it)
python -m venv .venv
pip install -r requirements.txt -r requirements-dev.txt
```

Activate the venv, or skip activation by calling `.venv/Scripts/python` (Windows) / `.venv/bin/python` directly:

| Shell | Command |
|---|---|
| Windows cmd | `.venv\Scripts\activate.bat` |
| Windows PowerShell | `.venv\Scripts\Activate.ps1` (if blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once) |
| macOS / Linux | `source .venv/bin/activate` |

```bash
uvicorn backend.main:app --reload --port 8000      # run from the project root
```

```bash
cd frontend
cp .env.example .env          # optional: change VITE_API_URL
npm install
npm run dev                   # http://localhost:5173
```

API docs: http://127.0.0.1:8000/docs. The first request that embeds text downloads the default embedding model (about 80 MB, once).

## Configuration

All backend settings are environment variables (or in `.env`); see `backend/config.py`.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | required | Gemini API key |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Model name (pin a version for reproducibility) |
| `LLM_RETRIES` | `3` | Retries on 429/5xx with exponential backoff |
| `CHROMA_DIR` | `data/chroma` | Where the vector store is persisted |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `600` / `100` | Chunking (characters) |
| `DEFAULT_K` / `MAX_K` | `3` / `10` | Chunks retrieved per question |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed origins |
| `MAX_UPLOAD_MB` | `10` | Upload size limit |
| `MIN_RELEVANCE` | `0.2` | Abstention gate: if the best chunk's cosine similarity is below this, the model is not called. **Provisional**; calibrate on an evaluation set. `0` disables |
| `SUMMARY_SINGLE_PASS_CHARS` | `30000` | Longer documents are summarised map-reduce |
| `SUMMARY_SECTION_CHARS` / `SUMMARY_WORKERS` | `20000` / `4` | Map-step section size and parallelism |
| `MAX_SUMMARY_CHARS` | `2000000` | Longest document `/summarize` accepts |
| `MAX_VERIFY_CLAIMS` | `8` | Claims checked per answer when `verify=true` |
| `CACHE_DIR` | `data/cache` | Summary cache (per document and model) |
| `APP_API_KEY` | empty (auth off) | If set, all endpoints except `/health` require header `X-API-Key` |
| `RATE_LIMIT_PER_MINUTE` | `30` | Per client (API key or IP), in memory per process; `0` disables |
| `VITE_API_URL` (frontend) | `http://127.0.0.1:8000` | Backend URL |
| `VITE_API_KEY` (frontend) | unset | Sent as `X-API-Key`. Visible to anyone who loads the page, so it is not a secret |

Changing the embedder on an existing `CHROMA_DIR` is refused at startup (vectors from different models are not comparable); use a new directory or re-upload.

## API

| Endpoint | Form fields | Returns |
|---|---|---|
| `POST /upload` | `file` | `doc_id`, `filename`, `chunks_created`, `word_count`, `pages` |
| `POST /ask` | `doc_id`, `question`, `k` (1-10, default 3), `verify` (bool, default false) | see below |
| `POST /summarize` | `doc_id` | `summary`, `cached`, `llm_calls` |
| `POST /translate` | `text` | `nepali_translation` |
| `DELETE /documents/{doc_id}` | - | `deleted` |
| `GET /health` | - | `status` |

`/ask` returns `answer`, `answerable`, `abstained_by` (`"retrieval_gate"`, `"model"` or `null`), `top_score`, `sources` (ranked; each has `id`, `page`, `start`, `end`, `score`, `text`; `start`/`end` are character offsets into that page's extracted text, and `page` is `null` for txt/docx), `cited` (source ids the answer references) and `verification` (per-claim `supported` / `unsupported` / `uncited`, only when `verify=true`). Source `id` is the number the model was told to cite, so `[2]` in the answer is `sources[1]`.

Each upload gets its own `doc_id`; questions only search that document. Errors return JSON `{"detail": "..."}`: 401 bad API key, 404 unknown document, 413 too large, 415 wrong type, 422 invalid/unreadable/empty, 429 rate limited (with `Retry-After`), 502 model error, 503 model overloaded after retries.

## Tests

```bash
pytest --cov=backend.ingestion --cov=backend.retrieval   # backend; fake LLM and embedder, no key or network
ruff check backend && ruff format --check backend
cd frontend && npm run lint && npx tsc -b && npm test
RUN_LIVE=1 pytest -m live -s                             # optional: injection corpus against the real model
```

CI (`.github/workflows/ci.yml`) runs all of the above except the live test.

## Evaluation set

`eval/` holds a 12-document corpus (papers, NIST reports, contracts), tooling to label questions against it, and machine-drafted questions awaiting human review. It is for the citation-fidelity and abstention studies in the roadmap. No result has been produced from it yet. See [eval/README.md](eval/README.md).

## Prompt-injection hardening

Uploaded documents are untrusted. Prompts delimit document text, strip look-alike delimiter tags from it, and instruct the model to treat it as data. The offline tests prove delimiters cannot be forged. Whether the *model* resists is empirical: the live test runs a 12-attack corpus (`backend/tests/injection_corpus.py`). Last result with `gemini-3.5-flash-lite`: 12/12 resisted, 12/12 still answered correctly. This is a small, mild corpus on one model, so read it as "no failures observed", not "secure".

## Known limitations

- Scanned/image-only PDFs are rejected (no OCR).
- Claim verification uses the same model family as the answer (an LLM judge), so it can share its blind spots. It is unvalidated until measured against human labels. An NLI verifier is planned, not implemented.
- Chunks never span a page break, so a fact split across two pages can be missed.
- Citations are the model's own `[n]` markers; the gate threshold and the verifier are unevaluated.
- Auth is a single shared key and the rate limiter is per process; neither is multi-user auth.
- Nepali translation is a plain prompt and has not been evaluated.

## License

MIT. See [LICENSE](LICENSE). The evaluation documents in `eval/` are third-party works under their own licences; see `eval/README.md`.
