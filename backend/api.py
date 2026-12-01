"""HTTP layer: wiring, validation and error mapping. Business logic lives in other modules."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from . import ingestion, prompts
from .config import Settings
from .embedding import DefaultEmbedder, Embedder
from .llm import LLM, GeminiLLM, LLMError, LLMNotConfigured, LLMUnavailable
from .retrieval import RetrievedChunk, VectorStore
from .security import RateLimiter, make_auth_dependency, make_rate_limit_dependency
from .summarize import SummaryCache, summarize_text
from .verification import LLMVerifier, Verifier, parse_citations, verify_answer

NOT_FOUND = "Document not found. Upload it again."


@contextmanager
def llm_errors() -> Iterator[None]:
    """Map LLM failures to HTTP errors."""
    try:
        yield
    except LLMNotConfigured:
        raise HTTPException(
            status_code=500, detail="GEMINI_API_KEY is not configured on the server."
        ) from None
    except LLMUnavailable:
        raise HTTPException(
            status_code=503, detail="The language model is busy. Please try again shortly."
        ) from None
    except LLMError:
        raise HTTPException(status_code=502, detail="The language model request failed.") from None


def source_json(i: int, c: RetrievedChunk) -> dict:
    return {
        "id": i,
        "chunk_index": c.chunk_index,
        "page": c.page,
        "start": c.start,
        "end": c.end,
        "score": round(c.score, 4),
        "text": c.text,
    }


def create_app(
    settings: Settings | None = None,
    llm: LLM | None = None,
    embedder: Embedder | None = None,
    verifier: Verifier | None = None,
) -> FastAPI:
    settings = settings or Settings()
    llm = llm or GeminiLLM(
        settings.gemini_api_key,
        settings.gemini_model,
        settings.llm_retries,
        settings.llm_retry_base_seconds,
    )
    verifier = verifier or LLMVerifier(llm)
    store = VectorStore(settings, embedder or DefaultEmbedder())
    summaries = SummaryCache(settings.cache_dir)

    app = FastAPI(title="Citewell")
    app.state.settings, app.state.store, app.state.llm = settings, store, llm
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def generate(prompt: str) -> str:
        with llm_errors():
            return llm.generate(prompt)

    def answer_question(question: str, doc_id: str, k: int, verify: bool) -> dict:
        chunks = store.query(doc_id, question, k)
        if not chunks:
            raise HTTPException(status_code=404, detail=NOT_FOUND)
        top = chunks[0].score
        base = {"top_score": round(top, 4), "verification": None}

        # Abstention gate: do not spend an LLM call (or risk a hallucination) on irrelevant context.
        if top < settings.min_relevance:
            return {
                **base,
                "answer": prompts.ABSTAIN_MESSAGE,
                "answerable": False,
                "abstained_by": "retrieval_gate",
                "sources": [],
                "cited": [],
            }

        answer = generate(prompts.build_qa_prompt(question, chunks))
        abstained = prompts.ABSTAIN_MESSAGE.lower() in answer.lower()
        result = {
            **base,
            "answer": answer,
            "answerable": not abstained,
            "abstained_by": "model" if abstained else None,
            "sources": [source_json(i, c) for i, c in enumerate(chunks, start=1)],
            "cited": [] if abstained else parse_citations(answer, len(chunks)),
        }
        if verify and not abstained:
            with llm_errors():
                claims = verify_answer(answer, chunks, verifier, settings.max_verify_claims)
            result["verification"] = [
                {"text": c.text, "citations": list(c.citations), "status": c.status} for c in claims
            ]
        return result

    # Everything except /health is authenticated (if a key is set) and rate limited.
    guarded = APIRouter(
        dependencies=[
            Depends(make_auth_dependency(settings.app_api_key)),
            Depends(make_rate_limit_dependency(RateLimiter(settings.rate_limit_per_minute))),
        ]
    )

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @guarded.post("/upload")
    async def upload_document(file: UploadFile = File(...)):
        filename = Path(file.filename or "document").name
        if Path(filename).suffix.lower() not in ingestion.ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=415, detail="Only .pdf, .docx and .txt files are accepted.")
        data = await file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413, detail=f"File too large. Limit is {settings.max_upload_mb} MB."
            )
        if not data:
            raise HTTPException(status_code=422, detail="The uploaded file is empty.")
        try:
            result = await run_in_threadpool(ingestion.ingest, data, filename, store, settings)
        except ingestion.IngestError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "message": "file processed",
            "doc_id": result.doc_id,
            "filename": result.filename,
            "chunks_created": result.chunks_created,
            "word_count": result.word_count,
            "pages": result.pages,
        }

    @guarded.post("/ask")
    async def ask_question(
        question: str = Form(..., min_length=1, max_length=settings.max_question_chars),
        doc_id: str = Form(...),
        k: int = Form(settings.default_k, ge=1, le=settings.max_k),
        verify: bool = Form(False),
    ):
        return await run_in_threadpool(answer_question, question, doc_id, k, verify)

    @guarded.post("/summarize")
    async def summarize_document(doc_id: str = Form(...)):
        text = await run_in_threadpool(store.get_text, doc_id)
        if text is None:
            raise HTTPException(status_code=404, detail=NOT_FOUND)
        cached = summaries.get(doc_id, getattr(llm, "model", ""))
        if cached:
            return {"summary": cached["summary"], "cached": True, "llm_calls": 0}
        if len(text) > settings.max_summary_chars:
            raise HTTPException(status_code=413, detail="Document is too long to summarize.")

        def work() -> tuple[str, int]:
            with llm_errors():
                return summarize_text(text, llm, settings)

        summary, calls = await run_in_threadpool(work)
        summaries.put(doc_id, getattr(llm, "model", ""), summary, calls)
        return {"summary": summary, "cached": False, "llm_calls": calls}

    @guarded.post("/translate")
    async def translate_text(
        text: str = Form(..., min_length=1, max_length=settings.max_translate_chars),
    ):
        return {"nepali_translation": await run_in_threadpool(generate, prompts.build_translate_prompt(text))}

    @guarded.delete("/documents/{doc_id}")
    async def delete_document(doc_id: str):
        if not await run_in_threadpool(store.delete, doc_id):
            raise HTTPException(status_code=404, detail=NOT_FOUND)
        summaries.delete(doc_id)
        return {"deleted": doc_id}

    app.include_router(guarded)
    return app
