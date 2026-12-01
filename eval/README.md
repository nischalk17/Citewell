# Evaluation set

Corpus, annotation tooling and (once you have reviewed it) the question set used to evaluate Citewell for
the research questions in [`PROJECT_ANALYSIS.md`](../PROJECT_ANALYSIS.md) §13:

- **RQ1** citation fidelity: does a cited source actually support the claim?
- **RQ2** calibrated abstention: does the system decline exactly when the document does not answer?

**Status:** the corpus and the tooling exist. The questions in `annotations/draft.jsonl` are
**machine-drafted and unreviewed**. Nothing is ground truth until you accept it with `review.py`
(see [GUIDELINES.md](GUIDELINES.md)). No result may be reported from `draft` items.

## Layout

```
eval/
  manifest.json        documents: source URL, licence, sha256        (committed)
  documents/           the PDFs, fetched by script                   (NOT committed)
  annotations/
    draft.jsonl        machine-drafted questions                     (committed)
    reviewed.jsonl     your decisions (created by review.py)         (committed once it exists)
    retest.jsonl       blind re-labels for self-agreement            (created later)
  scripts/             fetch, draft, review, validate, agreement
  tests/               tests for the tooling
  runs/                reserved for the evaluation harness output (M4)
  GUIDELINES.md        how to judge each item
```

## Corpus (12 documents + 1 control)

| Kind | Documents | Licence |
|---|---|---|
| Papers (5) | arXiv 2611.41869, 2611.41307, 2611.41053, 2611.40702, 2611.40039 (IR / LLM evaluation) | CC BY 4.0, checked on each abstract page |
| Reports (3) | NIST AI 100-1 (AI RMF), NIST CSWP 29 (CSF 2.0), NIST SP 800-218 (SSDF) | US Government works, public domain in the US |
| Contracts (4) | License, Distributor, Supply and Hosting agreements from CUAD v1 | CC BY 4.0 (CUAD); the underlying contracts are public SEC filings |
| Control (1) | `scanned-control.pdf`: three pages of SP 800-218 rasterised, no text layer | derived; used only to confirm rejection until OCR exists |

The corpus has 13 to 48 pages per document and about 1,950 chunks in total. See `manifest.json` for exact
sources. The PDFs are not committed because they are third-party works; rebuild them with:

```bash
python eval/scripts/fetch_documents.py            # downloads and verifies sha256 (CUAD zip is ~106 MB, cached)
python eval/scripts/make_scanned_control.py       # needs `pip install pymupdf` (not a project dependency)
```

The control PDF is not byte-reproducible (PyMuPDF output varies), so its checksum is informational.

## Workflow

```bash
python eval/scripts/draft_questions.py            # 1. machine drafts -> annotations/draft.jsonl (done once)
python eval/scripts/review.py                     # 2. YOU accept / edit / reject every item (interactive)
python eval/scripts/validate_annotations.py       # 3. every evidence quote must still exist in its page
python eval/scripts/review.py --retest 0.25       # 4. about a week later: blind re-label of 25% of items
python eval/scripts/agreement.py                  # 5. test-retest Cohen's kappa
```

Question types: `answerable` (verbatim evidence quote + page), `unanswerable` (the document does not
cover it), `near_miss` (uses the document's vocabulary but the asked-for detail is absent).

## How the drafts were made, and what that means

- Answerable drafts: the model saw one page excerpt and wrote a question, a short answer and a verbatim
  quote. A program then confirmed the quote exists on a page of the document; the page number comes from
  that check, not from the model. Drafts whose quote could not be found were discarded.
- Unanswerable and near-miss drafts are **not** machine-verifiable. For these, a second pass retrieves
  the top passages and asks the model whether they answer the question; "yes" results carry an
  `auto-flag` note and are shown to you first. Flags are hints, not decisions.

## Known limitations (state these in any write-up)

1. **Single annotator.** There is no inter-annotator agreement. The plan substitutes test-retest
   self-agreement (kappa on a blind re-label a week later). That measures consistency, not objectivity.
2. **Same-family drafting.** The questions were drafted by the model family that is later evaluated, which
   can favour that family's style. Human review, verbatim evidence and a different judge model for scoring
   mitigate this; they do not remove it.
3. **Contamination.** NIST, CUAD and widely read papers may be in a model's training data, so a model might
   answer from memory rather than from the document. Planned control: a closed-book run (no document); any
   item the model answers correctly without the document is flagged and reported separately. The arXiv
   papers are recent, but their absence from a given model's training data has not been verified.
4. **Small and narrow.** About 12 documents of three kinds, English only, text-layer PDFs only. Results
   will not generalise to scans, tables-heavy layouts or other languages.
5. **Parser effects.** Evidence is matched against Citewell's own PDF text extraction (pypdf). Tables and
   two-column layouts extract imperfectly, so some correct evidence cannot be matched or is garbled.
6. **API quota.** On the free tier (15 requests/minute for `gemini-3.5-flash-lite`) a full evaluation
   sweep is slow; budget for that, or use a paid key.
