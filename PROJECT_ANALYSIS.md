# Citewell — Project Analysis

> Scope: analysis only. No application code was changed. All findings come from reading the repository (`backend/main.py`, `frontend/src/**`, manifests, README, git history). Nothing was executed, so runtime behaviour described below is inferred from code and marked as such where it matters.
> Competitive and novelty statements are **preliminary**: no web/literature access was used. Verify before citing.

---

## 1. Executive summary

Citewell (formerly DocuMate) is a ~200-line FastAPI backend plus a ~200-line React component. It lets a user upload a PDF/DOCX/TXT, chunks it into ChromaDB, answers questions with Gemini 2.5 Flash, summarises, and translates answers into Nepali.

It is a **working prototype of the textbook RAG pipeline**, with no evaluation, no citations, no document isolation, and no security controls. Several core paths are broken or fragile:

- The browser cannot reach the API (no CORS).
- Every upload shares one global collection, and chunk IDs collide on the second upload.
- The API key was committed to Git in the first commit.

The product has no distinctive feature today; the Nepali translation is a prompt wrapper and everything else is commodity. The name "Citewell" points at the best research angle: **verifiable, well-cited answers**, meaning measurable attribution quality, calibrated abstention and robustness to adversarial documents. This is deliberately a different research line from multilingual evaluation (which you have already done), and multilingual work is out of scope here.

Recommendation: fix correctness and security first (small, mandatory), add an evaluation harness before adding features, then pursue one focused research question rather than many features.

**Action needed from you now:** the Gemini key in `backend/.env` was committed in the original history. You have since deleted the old GitHub repo, but a key that was ever pushed should be treated as compromised. **Revoke and rotate it** if you have not already.

---

## 2. Project overview

| Item | Finding |
|---|---|
| Purpose | Upload a document, then ask questions, summarise, translate answers to Nepali (existing feature; not a research focus) |
| Target users (inferred) | Individual students/readers |
| Size | `backend/main.py` 201 lines; `frontend/src/components/uploadfile.tsx` 202 lines; 0 tests |
| Maturity | Single-user demo; academic-assignment level |

### Actual workflow (from code)

```
Browser (React)                    FastAPI                       External
 pick file ── POST /upload ─────►  save temp_<filename>
                                   extract text (pypdf/docx/txt)
                                   RecursiveCharacterTextSplitter(600/100)
                                   collection.add(ids=id0..idN)  ──► Chroma (in-memory, default embedder)
                                   delete temp file
 type question ─ POST /ask ─────►  collection.query(k=3)  (all docs, global)
                                   prompt = context + question   ──► Gemini 2.5 Flash
 click Summarize ─ POST /summarize (re-uploads the whole file)
                                   full text → single prompt     ──► Gemini
 click Translate ─ POST /translate (answer text)                 ──► Gemini
```

---

## 3. Existing technology stack

- **Backend:** Python, FastAPI, Uvicorn, ChromaDB (`chromadb.Client()` = ephemeral in-memory), `langchain-text-splitters`, `pypdf`, `python-docx`, `google-genai`, `python-dotenv`.
- **Embeddings:** Chroma's default embedding function (implicit; never configured in code). Not explicit, so not controllable or reproducible.
- **LLM:** originally `gemini-2.5-flash`, hardcoded in three places. Google has since retired it for new users, so the default is now `gemini-3.5-flash-lite`, configurable via `GEMINI_MODEL` (found during M1 end-to-end testing).
- **Frontend:** React 19, TypeScript, Vite 7, Axios, Tailwind 4 (declared in the *root* `package.json`, not `frontend/package.json`).
- **Dependency manifest problems:** `requirements.txt` lists `langchain` and `sentence-transformers` (both unused) and **omits** `fastapi`, `chromadb`, `python-dotenv`, `google-genai`. The README tells users to `pip install` these manually. No versions are pinned.

---

## 4. Architecture analysis

**Layout:** one backend file mixes parsing, chunking, vector store, prompting, LLM client, and HTTP routes. One frontend component owns all state and all API calls. There is no layering, config module, or service boundary. For 200 lines this is acceptable. It will not survive any of the proposed enhancements, so a light split is needed first.

**Concrete defects (verified by reading the code):**

| # | Defect | Location | Effect |
|---|---|---|---|
| 1 | No CORS middleware; frontend at `:5173` calls `127.0.0.1:8000` | `main.py` (absent); `uploadfile.tsx` | Browser requests are blocked. README admits this. |
| 2 | Chunk IDs are `id0..idN` on every upload | `create_chunks_and_store` | Second upload reuses IDs. Chroma will reject or warn on duplicates, so later documents are not indexed correctly. |
| 3 | One global collection (`Pukar_Collection`), no document ID in metadata | `main.py` | `/ask` searches all documents ever uploaded. Cross-document and cross-user leakage. |
| 4 | `/upload` returns `chunks_created: num_chunk` where `num_chunk` is the **list of chunks**, not a count | `upload_document` | Full document text is sent back to the client. |
| 5 | `/upload` returns no `file_id`, but the frontend calls `onFileUploaded(res.data.file_id)` (undefined) | both | `App`'s `fileId` state is dead. |
| 6 | Document text is extracted **twice** per upload | `upload_document` | Wasted work. |
| 7 | `/summarize` requires re-uploading the file; summary state lives in the browser `File` object | both | Summary breaks after reload or if the file is replaced. |
| 8 | `PdfReader.extract_text()` can return `None` → `None + "\n"` raises `TypeError`. Scanned PDFs give empty text. | `extract_text_from_file` | 500 error, no OCR fallback. |
| 9 | Temp file removed only on the success path | `upload_document`, `summarize_document` | Files leak on any exception. |
| 10 | Sync Gemini calls inside `async def` handlers | all routes | Each LLM call blocks the event loop. One slow request stalls the server. |
| 11 | `__main__` block calls `summarize("essay.txt")` | bottom of `main.py` | Summarises the *string* "essay.txt", not the file. |
| 12 | `__main__` uses relative path `essay.txt`, README runs `uvicorn backend.main:app` | | Works from one cwd only. |
| 13 | Module raises at import if the key is missing | `main.py` | Fine for fail-fast, but breaks test imports. |
| 14 | Frontend swallows all errors to `console.log`; no user-facing error state | `uploadfile.tsx` | Failures look like nothing happening. |
| 15 | Translation unavailable until an answer exists; translation of summary not supported | | UX gap. |

**Scalability:** none. In-memory Chroma loses all data on restart, and there is no persistence layer, queue, or user model.

---

## 5. Existing feature inventory

| Feature | Status | Notes |
|---|---|---|
| Upload PDF/DOCX/TXT | Partial | Extension-only check; scanned PDFs, tables, headers ignored |
| Chunk + embed + store | Partial | Works once; breaks on second upload (defect 2) |
| Q&A with grounding prompt | Partial | Prompt asks for context-only answers; nothing verifies it; no citations; no relevance threshold |
| Summarise | Works, naive | Entire document in one prompt; fails on long documents; no map-reduce |
| Nepali translation | Works, naive | Prompt-only; no quality evaluation; translates only the answer |
| Persistence | **Missing** | Ephemeral Chroma |
| Auth / multi-user | **Missing** | |
| Tests / CI | **Missing** | |
| Docker / deployment | **Missing** | Listed as "future" in README |
| Chat history / multi-turn | **Missing** | Single question → single answer |

---

## 6. Technical strengths

- Correct, minimal RAG shape: split → embed → retrieve → grounded prompt.
- Sensible chunk defaults (600 chars / 100 overlap) with a recursive splitter.
- The "answer only from context, otherwise say not present" instruction is the right idea.
- Clean, small codebase that is easy to understand and safe to restructure.
- Nepali translation exists as a convenience feature (naive, but harmless).
- Modern frontend toolchain (Vite, TS, Tailwind 4).

## 7. Technical weaknesses

See the defect table in §4. In short: no isolation between documents, no evaluation, no citations, no persistence, no tests, a broken dependency manifest, hardcoded configuration, and a single-component frontend with no error handling.

The README also contains inaccuracies:

- It says the project structure is complete, but it omits `.vscode/`.
- It lists "Tailwind CSS" under frontend dependencies, but it is not in `frontend/package.json`.
- It describes `/upload` as returning "chunks created" when the code returns the chunk list.

---

## 8. Security findings

Severity is my assessment. No secret values are reproduced here.

| Sev | Finding | Evidence |
|---|---|---|
| **Critical** | **API key committed to Git history and pushed.** `backend/.env` was added in the first commit and deleted in `98b1857`. It remains retrievable from the GitHub history. | `git log --all` showed `A backend/.env` then `D backend/.env`. |
| High | **Path traversal / file overwrite:** `file_path = f"temp_{file.filename}"` uses the client-supplied filename verbatim. A name like `../../x` writes outside the working directory. | `upload_document`, `summarize_document` |
| High | **No authentication or authorisation.** Anyone who can reach the port can upload, query everyone's documents, and spend your Gemini quota. | all routes |
| High | **Cross-document data leakage** via the single global collection. | defect 3 |
| Medium | **No upload size limit or file-type verification** (extension only). Large files exhaust memory; `/summarize` sends the whole document to the LLM (cost and DoS). | |
| Medium | **Prompt injection:** retrieved text and the question are concatenated into one prompt with no delimiters. A malicious document can override the "answer only from context" rule. | `rag_query` |
| Medium | **No rate limiting**, so unbounded LLM spend. | |
| Medium | **Temp-file races:** two uploads of the same filename collide. | |
| Low | `__pycache__/*.pyc` and, in the last commit, `node_modules/` were tracked. | git history |
| Low | `.gitignore` was malformed (`.env` / `env`, no trailing newline, no `node_modules`). **Fixed in the new `.gitignore`.** | |
| Low | Unpinned Python dependencies; no vulnerability scanning. | `requirements.txt` |
| Info | Raw exception text is not intentionally returned, but unhandled errors will surface as 500 stack traces in debug mode. | |

---

## 9. Performance findings

(Inferred from code; nothing was benchmarked.)

- Blocking LLM calls on the event loop (defect 10).
- Text extracted twice per upload; summarise re-extracts again.
- Whole-document summarisation: latency and cost scale with document length and will exceed context limits for large files.
- Chroma default embedder runs locally on CPU on first use (model download on first query/add). This is slow on cold start and unconfigured.
- Retrieval always returns `k` chunks, even when none are relevant. That wastes tokens and invites hallucination.
- No caching of summaries or translations.

---

## 10. UX / UI findings

- Single card titled "File Q&A System", while the navbar says "DocuMate - Talk to Your Documents". No coherent identity.
- Marquee tagline animated across the navbar is a distraction, not information, and is inaccessible.
- Gradient background, default Tailwind buttons in four different colours (blue, green, purple, yellow) with no meaning.
- Upload gives no success confirmation, progress, or file name/size/chunk-count feedback. Failures are silent (console only).
- The Upload button state is the only loading indicator; answers appear with no sources.
- No chat history, no document list, no empty states, no keyboard or ARIA support (unlabeled inputs, colour-only state).
- Variable named `dataAyo`; handler names mix camelCase and snake_case. Hardcoded API URL.
- Not responsive-tested; the `fixed` navbar can overlap content.

---

## 11. AI/ML opportunities (justified ones only)

Only items that fix a demonstrable weakness are listed.

1. **Citations and source highlighting.** Return chunk IDs, page numbers, and text spans with every answer. This is the single biggest credibility upgrade and a prerequisite for evaluation.
2. **Relevance gating / abstention.** Use a retrieval-score threshold (and optionally an LLM-based support check) so the system declines when nothing relevant is retrieved. Today it always passes `k` chunks and relies on the prompt alone.
3. **Explicit embedder behind an interface.** Replace the implicit default embedder with a chosen, configurable English model (e.g. a BGE or E5 variant; choose by measurement on the eval set), so retrieval quality can be compared across models.
4. **Hybrid retrieval + reranking** (BM25 + dense, cross-encoder rerank). Worth doing only if the evaluation harness shows retrieval is the bottleneck.
5. **Map-reduce / hierarchical summarisation** for long documents.
6. **Answer faithfulness check** (claim-level entailment against retrieved chunks).
7. **Evaluation harness** (retrieval and generation metrics); see §14.

Not recommended without evidence: agents, fine-tuning, GraphRAG, or multi-model ensembles. They add complexity with no demonstrated need.

---

## 12. Competitive analysis (preliminary, from general knowledge, not verified)

| Capability | Citewell (today) | NotebookLM | ChatPDF | PrivateGPT | AnythingLLM | Khoj |
|---|---|---|---|---|---|---|
| Multi-doc workspaces | ✗ (one global pool) | ✓ | limited | ✓ | ✓ | ✓ |
| Inline citations | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Persistence | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Self-hostable | ✓ (barely) | ✗ | ✗ | ✓ | ✓ | ✓ |
| Local/offline LLM option | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ |
| Evaluation tooling | ✗ | n/a | n/a | ✗ | ✗ | ✗ |
| Auth / multi-user | ✗ | ✓ | ✓ | partial | ✓ | ✓ |

**Honest reading:** on general features Citewell is far behind and should not try to catch up. The realistic gaps competitors leave open (to be verified) are:

- **Measured, published attribution quality.** Competitors show citations, but I am not aware of any that expose per-answer citation-precision numbers or open evaluation tooling.
- **Transparent, calibrated abstention.**
- **Reproducible, open evaluation** that a user can run on their own documents.

---

## 13. Research opportunities (preliminary novelty)

Scope note: these are intentionally **not** multilingual or cross-lingual. That area is already covered by your earlier research project.

**Literature check done (2026-12-02), abstract-level, targeted rather than systematic.** Full findings,
sources and the verified / unverified split are in [`docs/research/literature_review.md`](docs/research/literature_review.md).
Headline: **no part of this is a novel algorithm, and RQ1 and RQ2 overlap existing work.** The defensible
contribution is empirical: a released, licensed, human-reviewed evaluation set for grounded QA over mixed
real-world PDFs, plus measurements of verifier choice (RQ1) and of a cheap abstention gate against an
LLM sufficiency check (RQ2). Frame them as replication and extension. The questions below are the
original wording; the revised versions are in the table at the end of this section.

### RQ1 — Citation fidelity: does post-hoc span verification beat prompt-only citing? (original wording; **revised below**)

> **Overlap found:** Saxena et al. 2025 (arXiv 2509.21557) already compare generation-time and post-hoc citation on four attribution datasets and recommend a post-hoc-first approach. Post-hoc verification also cannot show citation *faithfulness* (Wallat et al. 2024, arXiv 2412.18004), only correctness.

- **Problem:** LLMs asked to cite often attach citations that do not support the claim. Users trust the citation marker.
- **Gap (to verify):** Many benchmarks measure attribution on open-domain QA; less is known about how well *cheap, deployable* verification works on *user-supplied PDFs/DOCX* with messy layout.
- **Method:** On one question set, compare pipelines:
  - (A) Answer with no citations (baseline).
  - (B) Prompt-only citing: the model emits chunk IDs.
  - (C) B plus post-hoc verification: each claim is checked against its cited chunk (NLI model or an LLM judge), and unsupported claims are dropped or flagged.
  - (D) C plus sentence-level span extraction, so the cited evidence is a span rather than a whole chunk.
- **Implementation:** a pipeline config object, a claim splitter, a verifier interface (NLI vs LLM), and a batch runner.
- **Metrics:** citation precision and recall (ALCE-style); answer correctness; claim-level support rate; latency and cost per answer; percent of claims removed by verification.
- **Setup:** about 100–200 questions over 10–20 English documents of mixed type (reports, papers, contracts, OCR'd scans), with a human-labelled subset for judge validation, at least two annotators, agreement reported.
- **Expected contribution:** an empirical comparison of verification strategies on real-world document types, plus a released evaluation set and harness.
- **Limitations and threats:** small dataset; LLM-judge bias and self-preference (Gemini judging Gemini; mitigate with a different judge model and a human subset); model version drift (pin and record); annotator subjectivity on "supports".

### RQ2 — Calibrated abstention (original wording; **revised below**)

> **Closest prior art:** Joren et al., "Sufficient Context" (ICLR 2025, arXiv 2411.06037), uses an LLM sufficiency autorater for selective generation. AbstentionBench (2506.09038) and DeclineCraft (2610.28340) cover abstention benchmarking.

- **Problem:** The system should say "not in the document" exactly when it isn't. How well do retrieval-score thresholds, LLM self-checks and entailment checks predict answerability?
- **Method:** the same dataset, with unanswerable and near-miss questions as a controlled subset. Compare threshold-based, prompt-based and NLI-based abstention.
- **Metrics:** abstention F1, AUROC of the answerability score, false-abstention rate, calibration error (ECE).
- **Limitations:** "answerable" is subjective; score distributions are document-dependent.

### RQ3 (optional) — Structure-aware chunking for real documents (**dropped after the literature check**)

- **Problem:** Fixed 600-character splitting ignores headings, tables and page boundaries.
- **Method:** compare fixed-size, heading/section-aware and page-aware chunking on retrieval recall@k and downstream citation precision.
- **Limitations:** results may depend heavily on the document mix. Only worth running if the harness shows retrieval is a bottleneck.

### RQ4 (optional) — Robustness to indirect prompt injection (**demoted to engineering after the literature check**)

> Citewell's current defence (delimiting plus tag removal) is the weakest variant in Hines et al., "Spotlighting" (arXiv 2403.14720); datamarking is stronger. Indirect injection is established (Greshake 2023, BIPIA 2312.14197).

- **Problem:** Uploaded documents are untrusted input and can contain instructions aimed at the model.
- **Method:** a corpus of injected documents (instruction override, exfiltration, citation spoofing); compare delimiting and instruction-hierarchy defences, and measure attack success rate against utility cost.
- **Limitations:** attack coverage is never exhaustive; report "tested against this corpus", not "secure".

These are small, measurable studies. They are **not** claimed to be novel algorithms. RQ1 and RQ2 share one dataset and harness, which keeps the scope realistic.

### Revised questions after the literature check

| | Revised question | Why |
|---|---|---|
| **RQ1** | On user-supplied PDFs (papers, standards, contracts), how do verifiers (LLM judge from a different family, MiniCheck, generic NLI) compare on citation precision, recall, cost and latency, with and without verify-and-flag on top of inline citing? Replication and extension of Saxena et al. | The general comparison is published; verifier choice on messy real documents is the open part, and evidence on verifier transfer is mixed (Ding et al. 2026). |
| **RQ2** | How far does a retrieval-score gate get compared with a sufficient-context autorater (and both combined) on answerable, unanswerable and near-miss questions? AUROC, risk-coverage, calibration error, closed-book control. | The LLM-autorater route is published; the cheap gate on near-misses is the narrow gap, and a negative result is likely and valid. |
| RQ3 | Dropped | Prior evidence says structure-aware chunking does not reliably win; LegalBench-RAG already covers CUAD retrieval. |
| RQ4 | Engineering only | No research gap; add datamarking, evaluate on a BIPIA subset. |

**Label layers.** The current evaluation set (questions, gold answers, evidence quotes) supports RQ2 and
retrieval/answer metrics. RQ1 additionally needs human labels on *generated* claims (supported by the
cited chunk or not), about 200 to 300 of them. That layer does not exist yet. Verified citations show
correctness, never faithfulness.

---

## 14. Proposed standout enhancements

Priority: P0 = must, P1 = high, P2 = worthwhile, P3 = optional. Complexity: L/M/H. Success metrics are in `ENHANCEMENT_ROADMAP.md`.

### A. High-impact functional

| # | Enhancement | Problem → Why | Implementation | Libs | Cx | Pri | Depends on |
|---|---|---|---|---|---|---|---|
| F1 | **Document-scoped collections + persistence** | Global in-memory store leaks and loses data | `chromadb.PersistentClient`, a UUID `doc_id` per upload, metadata filter on query, return `doc_id` | chromadb | L | P0 | — |
| F2 | **Citations with page/chunk provenance** | Answers can't be checked | Store page and char offsets per chunk; return top chunks with scores; UI shows source cards and highlights | pypdf | M | P0 | F1 |
| F3 | **Abstention gate** | The model answers weakly supported questions | Score threshold + optional support check; return an explicit `answerable` flag | — | M | P1 | F2 |
| F4 | **Multi-turn chat with history** | One-shot Q&A | Server-side session, query rewriting using history | — | M | P2 | F1 |
| F5 | **Long-document summarisation** | Whole-doc prompt fails on long files | Map-reduce over chunks, cached per `doc_id` | — | M | P1 | F1 |
| F6 | **OCR fallback** for scanned PDFs | Empty text | Detect empty pages → OCR | pytesseract / ocrmypdf | M | P3 | — |

### B. Advanced technical

| # | Enhancement | Details | Cx | Pri | Depends on |
|---|---|---|---|---|---|
| T1 | **Explicit embedder interface** | Pluggable embedder; configure by env; benchmark candidate English models vs the default | M | P1 | F1 |
| T2 | **Hybrid retrieval + cross-encoder rerank** | BM25 (`rank-bm25`) + dense, RRF fusion, reranker. Adopt only if the eval shows a gain. | M | P2 | T1, E1 |
| T3 | **Async/background ingestion** | Run blocking work in a threadpool (`run_in_threadpool`) / job status endpoint; move to a queue only if needed | M | P1 | F1 |
| T4 | **Claim-level verifier** (the core of RQ1) | Claim decomposition + entailment (NLI model or LLM) against the cited chunk | H | P1 | F2 |
| T5 | **Prompt-injection hardening** | Delimited context, instruction hierarchy, output schema, injection test cases | L | P1 | — |

### C. Research-oriented

| # | Enhancement | Details | Cx | Pri | Depends on |
|---|---|---|---|---|---|
| E1 | **Evaluation harness** | CLI that runs a config over a Q/A set and reports recall@k, MRR, correctness, faithfulness, abstention, latency, cost; every run saved with git SHA, model versions, and seed | M | P0 | F2 |
| E2 | **Citation/QA evaluation set** | 100–200 annotated Q/A over 10–20 English docs, including unanswerable and near-miss items, with gold supporting spans | M (human effort) | P0 | — |
| E3 | **Pipeline ablation runner** | Configs A–D from RQ1 | M | P1 | E1, T4 |
| E4 | **Abstention study** | RQ2 | M | P2 | E1, F3 |

### D. Product-level

| # | Enhancement | Details | Cx | Pri | Depends on |
|---|---|---|---|---|---|
| P1 | **Design system and layout rebuild** | Coherent identity; sidebar of documents + chat pane + source panel; remove marquee; consistent colour semantics | M | P1 | F1, F2 |
| P2 | **Error/loading/empty states and toasts** | Replace `console.log` | L | P0 | — |
| P3 | **Accessibility pass** | Labels, focus order, contrast, keyboard use, `aria-live` for answers | L | P1 | P1 |
| P4 | **Evidence view** | Side-by-side answer and highlighted source span; per-claim support badge from the verifier | M | P1 | F2, T4 |
| P5 | **Auth (single-tenant API key or OAuth) + rate limiting** | `slowapi`, per-user quotas | M | P1 | F1 |
| P6 | **Docker Compose + CI** | One-command run; lint, type-check, tests on PR | L | P1 | — |
| P7 | **Observability** | Structured logs, request IDs, token/cost counters per request | L | P2 | — |

---

## 15. Prioritized roadmap (summary)

Details, milestones, and completion criteria are in [`ENHANCEMENT_ROADMAP.md`](ENHANCEMENT_ROADMAP.md).

1. **Critical fixes:** rotate the key, CORS, ID collisions, document scoping, path traversal, size/type limits, dependency manifest, error states.
2. **Engineering excellence:** module split, config, tests, CI, async handling.
3. **Advanced capabilities:** citations, claim verification, abstention, persistence, summarisation.
4. **Research differentiation:** evaluation harness, citation/QA dataset, verification and abstention ablations.
5. **Product polish:** design system, accessibility, Docker, docs, observability.

---

## 16. Technical recommendations

1. **Do not add features before the evaluation harness exists.** Otherwise there is no evidence anything improved.
2. Keep FastAPI + Chroma + Gemini. They are adequate, so replacing them is unjustified. Add an interface around the embedder and LLM so models can be swapped and compared.
3. Make everything configurable via one settings module (model names, chunk size, `k`, thresholds, CORS origins, upload limits), so the research configs are reproducible.
4. Pin all dependencies and generate a lockfile.
5. Move the temp-file handling to `tempfile.NamedTemporaryFile` (or process in memory) and ignore client filenames.
6. Pick **one** research question (RQ1, with RQ2 sharing its data) and do it well rather than spreading across many features.

---

## 17. Risks and limitations

- **Key exposure** is already real; rotation is the only mitigation.
- **LLM-judge validity** is unproven, including self-preference when the same vendor generates and judges. Keep a human-labelled subset and report agreement.
- **Model drift:** hosted Gemini models change; record versions and cache outputs for reproducibility.
- **Dataset effort:** building E2 is the real bottleneck for the research track and is human work.
- **Novelty is unverified;** a literature check may reveal prior work, and the contribution should then be framed as replication/extension on user-supplied document types.
- **Cost/quotas** of Gemini during evaluation sweeps.
- **Scope creep:** the roadmap contains more than one person can finish. P0/P1 items are the minimum coherent project.
- **Not done in this analysis:** no code was executed, no dependency vulnerability scan, no frontend build, no live benchmark. All performance claims are code-reading inferences.

---

## Appendix — Git cleanup performed

- Verified: one repository rooted at the project directory; no submodules or nested `.git`.
- Old `origin` remote removed; the old `.git` (including all local commits and branches) was deleted and replaced by `git init -b main`.
- Current state (re-verified): branch `main`, **zero commits, zero objects, no remotes, no tags**. Your global Git config was not touched.
- No project source, assets, `.vscode`, or `.env` was deleted. `.env` is present locally and ignored by `.gitignore`.
- `.gitignore` covers `.env*` (keeping `.env.example`), `node_modules/`, `__pycache__/`, `.venv/`, `temp_*`, `chroma_db/`, build output, and OS files.
- Per your instructions, **no remote has been added** and nothing was committed or pushed. Your new repository is `https://github.com/nischalk17/Citewell.git`; the commands to connect it are in the hand-off message.
- You report the old GitHub repo is deleted. Because its history once contained an API key, rotate that key if you have not.
