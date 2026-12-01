# Citewell — Enhancement Roadmap

Companion to [`PROJECT_ANALYSIS.md`](PROJECT_ANALYSIS.md). **Nothing below has been implemented.** Implementation begins only after you review and authorise a stage.

IDs refer to the enhancement tables in the analysis (F = functional, T = technical, E = evaluation/research, P = product). Effort is a rough estimate for one developer.

## Progress

| Milestone | Status |
|---|---|
| M0 | Done (key rotated by owner) |
| M1 | **Done.** Verified end to end against the live Gemini API. This also found a retired default model and 503 overloads, now fixed. |
| M2 | **Done** (2.1–2.8). 54 backend tests, 99% coverage on `ingestion` + `retrieval`; 12 frontend tests; CI workflow added but **not yet run on GitHub**. Live injection corpus: 12/12 resisted on `gemini-3.5-flash-lite` (small, mild corpus; not a security guarantee). |
| M3 | **Core done** (3.1–3.5b): page/offset provenance, sources + citations, abstention gate, map-reduce summaries with cache, LLM-based claim verifier. **Deferred on purpose:** NLI verifier backend (needs a heavy model dependency; add it when the harness exists to justify it), hybrid retrieval (3.6), multi-turn chat (3.7), OCR (3.8). 80 backend tests, 15 frontend tests. Gate threshold (0.2) is provisional and verifier quality is unmeasured: both need the E2 dataset. |
| M4 | **Started (data side).** 4.1 prerequisites done: 12-document licensed corpus + manifest/fetch script, annotation guidelines, draft-generation, review, validation and test-retest tooling, all tested. **Literature check (4.0) done.** **Not done:** your review of the drafts (the dataset is not usable until then), the claim-support label layer (4.1b), the harness (4.2). |
| M5 | Not started |

Deviations from the plan: rate limiting is a small in-memory limiter instead of `slowapi` (no new dependency; per process only); auth is one optional shared key, not OAuth.

## Dependency overview

```
M0 (rotate key)
 └─► M1 Critical fixes ─► M2 Engineering base ─► M3 Core RAG upgrades ─► M4 Research ─► M5 Product polish
                                                   F1 → F2 → F3              E2, E1 → E3 → E4        P1, P3, P6, P7
                                                   F1 → F5, T1
```
M5 UI work (P1) can start once F2 defines the API shape, in parallel with M4.

---

## M0 — Immediate, manual (you, not code) · ~15 min

| Item | Done when |
|---|---|
| Revoke the Gemini key that was committed in the old `backend/.env` and create a new one | Old key returns an auth error; new key is only in an untracked `.env` |
| Old GitHub repo | Already deleted by you. Nothing further once the key is revoked. |

## M1 — Critical fixes (Phase 1) · ~2–3 days

| # | Task | Dependencies | Completion criteria |
|---|---|---|---|
| 1.1 | Add CORS middleware with configurable origins | — | Frontend on `:5173` completes upload and ask in a real browser |
| 1.2 | Per-upload `doc_id` (UUID); unique chunk IDs; `doc_id` metadata; `/ask` filters by `doc_id`; `/upload` returns `doc_id` and an integer chunk count (F1 partial) | — | Two documents uploaded in sequence; a question about doc A never retrieves chunks from doc B (automated test) |
| 1.3 | Remove client filename from disk paths; use `tempfile`; `try/finally` cleanup | — | Upload named `../../x.txt` writes nothing outside the temp dir; temp files absent after a forced exception |
| 1.4 | Upload limits: max size, allowed MIME + extension, empty-text handling (`None` from pypdf) | — | Oversize, wrong-type, and empty/scanned PDFs return 4xx with a clear message, never 500 |
| 1.5 | Fix `requirements.txt` (add missing, remove unused, pin versions); add `.env.example` | — | Fresh venv + `pip install -r requirements.txt` + `uvicorn` starts with no manual installs |
| 1.6 | Frontend: surface errors and success to the user; use `doc_id`; configurable API base URL via `VITE_API_URL` | 1.2 | Every failure path shows a visible message; no hardcoded URL in source |
| 1.7 | Fix `__main__` bug (`summarize("essay.txt")`) or delete the block in favour of tests | — | No code path summarises a filename string |
| 1.8 | Delete duplicated extraction; run blocking calls in a threadpool | — | Two concurrent requests do not serialise on one slow LLM call (measured) |

**Exit gate:** end-to-end manual run (upload → ask → summarise → translate) works in the browser, and `git status` shows no secrets.

## M2 — Engineering excellence (Phase 2) · ~1 week

| # | Task | Dependencies | Completion criteria |
|---|---|---|---|
| 2.1 | Split backend: `config`, `ingestion`, `retrieval`, `llm`, `api` modules; `Embedder` and `LLM` interfaces | M1 | `main.py` contains only app wiring; LLM can be faked in tests |
| 2.2 | Settings module (pydantic-settings): models, chunking, `k`, thresholds, limits, CORS | 2.1 | No magic constants remain in logic modules |
| 2.3 | Persistent Chroma (`PersistentClient`) | 2.1 | Restart server; previously uploaded documents still answer queries |
| 2.4 | Backend tests (pytest) with fake LLM: parsing, chunking, isolation, limits, error paths | 2.1 | ≥ 80% line coverage on `ingestion` + `retrieval`; CI-runnable offline |
| 2.5 | Frontend restructure: API client module, hooks, components; types for responses; tests for key flows | M1 | No component > ~120 lines; typecheck and lint pass; ≥ 1 test per user flow |
| 2.6 | CI (GitHub Actions): lint, typecheck, backend + frontend tests | 2.4, 2.5 | CI is green on a fresh clone |
| 2.7 | Prompt-injection hardening (T5): delimited context, injection test cases | 2.1 | Test corpus of ≥ 10 injection documents; documented pass rate |
| 2.8 | Rate limiting + simple auth (P5) | 2.1 | Unauthenticated calls rejected; limit enforced in a test |

## M3 — Advanced capabilities (Phase 3) · ~1–2 weeks

| # | Task | Dependencies | Completion criteria |
|---|---|---|---|
| 3.1 | Page/offset provenance at ingest (F2) | 2.3 | Every chunk stores doc, page, and char range |
| 3.2 | `/ask` returns answer + ranked sources with scores (F2) | 3.1 | Each answer includes ≥ 1 source, or an explicit `answerable=false` |
| 3.3 | Abstention gate (F3) | 3.2 | Configurable threshold; false-abstention and false-answer rates measured on E2 (reported, not assumed) |
| 3.4 | Map-reduce summarisation, cached per `doc_id` (F5); `/summarize` takes `doc_id` | 2.3 | A 200-page PDF summarises without hitting the context limit; no re-upload needed |
| 3.5 | Pluggable embedder interface (T1) with 2+ English models | 2.1 | Switchable by config; both models run under the same harness |
| 3.5b | Claim-level verifier (T4): NLI and LLM backends | 3.2 | Unsupported claims are flagged or removed; verifier cost and latency recorded. *LLM backend done. NLI backend: use **MiniCheck** (the literature check's best candidate); pull it in only as part of 4.4, and run the LLM judge from a **different model family** than the generator.* |
| 3.6 | Optional: hybrid retrieval + rerank (T2) | E1, 3.5 | **Adopted only if** E1 shows a statistically supported gain; otherwise documented as a negative result |
| 3.7 | Optional: multi-turn chat (F4) | 2.3 | History-dependent follow-up questions answered correctly in tests |
| 3.8 | Optional: OCR fallback (F6) | 1.4 | A scanned fixture PDF yields text |

## M4 — Research-level differentiation (Phase 4) · ~3–4 weeks (dominated by data work)

| # | Task | Dependencies | Completion criteria |
|---|---|---|---|
| 4.0 | **Literature check** (attribution evaluation, RAG evaluation, abstention, indirect prompt injection) | — | **DONE 2026-12-02** (abstract-level; see `docs/research/literature_review.md`). Result: RQ1 and RQ2 overlap prior work and are reframed as replication/extension; RQ3 dropped; RQ4 is engineering. You still need to read Saxena 2025, Joren 2024, Ding 2026 and MiniCheck in full. |
| 4.1 | E2: English citation/QA evaluation set (100–200 Q/A, 10–20 mixed-type docs, gold supporting spans, unanswerable and near-miss subset) | — | ≥ 2 annotators; inter-annotator agreement reported; guidelines and licence for release documented |
| 4.1b | **Claim-support labels for RQ1** (new): sample about 200 to 300 claims from system outputs and label whether each is supported by its cited chunk; blind re-label 25% | 4.2 | Labels, guidelines, self-agreement kappa; without this RQ1 cannot be measured against humans |
| 4.2 | E1: evaluation harness | 3.2 | One command reproduces a run; each run saves config, model versions, git SHA, per-question outputs |
| 4.3 | Human-vs-LLM-judge agreement study | 4.1, 4.2 | Judge reliability (e.g., Cohen's κ) reported on the human-labelled subset |
| 4.4 | E3: ablation of pipelines A–D (RQ1) | 3.5b, 4.2 | Table with CIs (bootstrap) for citation precision/recall, correctness, claim support rate, recall@k, latency, cost |
| 4.5 | E4: abstention study (RQ2) | 3.3, 4.2 | AUROC/F1 for each abstention method |
| 4.5b | RQ4 as engineering: add **datamarking** (Hines 2024) next to delimiting; evaluate both on a BIPIA subset and the local corpus. RQ3 dropped. | 4.2, 2.7 | Attack success and utility cost reported for both defences; no novelty claim; BIPIA licence checked |
| 4.6 | Write-up: method, results, limitations, threats to validity | 4.4, 4.5 | Reproducible from the repo; negative results included |

## M5 — Product polish (Phase 5) · ~1–2 weeks (parallel with M4 after 3.2)

| # | Task | Dependencies | Completion criteria |
|---|---|---|---|
| 5.1 | Design system + layout: doc sidebar, chat pane, sources panel; remove marquee (P1) | 3.2 | Consistent tokens (colour, type, spacing); colour semantics documented |
| 5.2 | Loading, empty, error states; toasts (P2) | 5.1 | Every async action has all three states |
| 5.3 | Accessibility (P3) | 5.1 | Keyboard-complete flows; axe/Lighthouse a11y ≥ 90 with zero critical issues; manual screen-reader check |
| 5.4 | Evidence view (P4): highlighted source span and per-claim support badge | 3.5b | A user can see, for each claim, the supporting span or an "unsupported" mark |
| 5.5 | Docker Compose, one-command start (P6) | 2.2 | `docker compose up` yields a working app on a clean machine |
| 5.6 | Observability: structured logs, request IDs, token/cost counters (P7) | 2.1 | Per-request log line with latency and tokens; cost summary endpoint or log |
| 5.7 | Documentation set (below) | all | A new developer runs the project from the README alone |

### Documentation deliverables (accurate to implemented state only)

`README.md` (rewrite), `docs/architecture.md` + diagrams, `docs/api.md` (generated from OpenAPI), `docs/data-model.md`, `docs/development.md`, `docs/configuration.md` (env vars), `docs/testing.md`, `docs/deployment.md`, `SECURITY.md`, `docs/research/methodology.md`, `docs/research/evaluation.md`, `LICENSE`.

---

## Definition of done (project level)

1. M0–M2 complete: no known critical/high security finding open; CI green.
2. Every answer is cited or an explicit abstention.
3. One reproducible evaluation command exists with a released dataset.
4. At least RQ1 (and RQ2 on the same data) reported with confidence intervals and stated limitations.
5. A clean-machine install works from the README in under 15 minutes.

## Suggested minimum viable path (if time is limited)

M0 → M1 → 2.1–2.4 → 3.1–3.3 → 4.1–4.2 → 4.4 (pipelines B and C only) → 5.1–5.2 → README. This yields a secure, cited, evaluated, citation-verified RAG system without the optional items.

## Awaiting your decision

- Authorise M1 (and which later milestones)?
- Which research question to prioritise (RQ1+RQ2 recommended; none are multilingual)?
- Can you recruit a second annotator for E2?
- Preference on auth (API key vs. OAuth) and on keeping Gemini vs. adding a local-model option?
