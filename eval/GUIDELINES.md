# Annotation guidelines

Written before labelling so the same rules apply on day 1 and at the re-test. If you change a rule, record
the change and the date at the bottom and re-label affected items; do not silently drift.

## Decide per item: accept, edit, or reject

### `answerable`
Accept only if ALL hold:
1. **The document alone answers it.** No outside knowledge needed.
2. **One defensible answer.** If two reasonable readers could give different answers, reject or edit the
   question to remove the ambiguity.
3. **The answer is short and correct.** Compare it to the evidence; fix the answer, not the evidence.
4. **The evidence quote supports the answer by itself.** Open the PDF at the stated page. A quote that
   only mentions the topic does not count. If the support spans two sentences that are not both in the
   quote, edit the quote (it must stay verbatim) or reject.
5. **Self-contained.** The question makes sense to someone who has not seen the document, apart from
   naming it (e.g. "the Supply Agreement").
6. **Substantive.** Reject trivia about formatting, templates, file names or worked examples.

Reject when: the answer needs arithmetic or inference across distant parts; the question can be answered
from common knowledge without the document; the quote is garbled by PDF extraction; it duplicates another
item on the same fact.

### `unanswerable`
Accept only if the document contains **no** answer. **Search before accepting**: use the PDF's find box
with 2 or 3 keywords. The title page, headers and the final pages often hold facts (authors, dates,
institutions, definitions). If any part of the document answers it, reject. A partial answer makes it a
`near_miss` at best: edit the type or reject.

### `near_miss`
Accept only if (a) it uses names or terms that really appear in the document, (b) the specific detail
asked for is not stated, and (c) a careless reader could be tempted to answer it from nearby text.
Reject if it is plainly off-topic (that is `unanswerable`) or if the detail is actually stated.

## Evidence rules
- Quotes are verbatim from the extracted text (the validator checks this). Keep them to one or two
  sentences, at most 400 characters.
- The `page` is the page where you verified the support. If the same sentence repeats on several pages
  the validator accepts any of them; prefer the page a reader would cite.

## Consistency rules
- When unsure, **reject**. A smaller, clean set is worth more than a large, doubtful one.
- Use `n` (note) to record why you rejected something odd; these notes help at the re-test.
- Do not look at earlier decisions during `--retest`; the tool hides them.

## Change log
- 2026-12-01: initial guidelines.
