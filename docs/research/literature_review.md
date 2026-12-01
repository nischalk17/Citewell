# Literature check (roadmap item 4.0)

Date: 2026-12-02. Scope: prior work relevant to research questions RQ1 to RQ4 in
[`PROJECT_ANALYSIS.md`](../../PROJECT_ANALYSIS.md) §13. Multilingual work is out of scope on purpose.

## How this was done, and what it can and cannot support

- About 16 web searches, then the primary abstracts of the key papers were fetched from the arXiv API.
  "Verified" below means **the abstract was read from arXiv**. It does not mean the full paper was read.
- Some items appear only in search-engine summaries. They are marked *(search summary only)* and must be
  read before anything is cited from them.
- Many 2026 items are preprints that may not be peer reviewed.
- This is a targeted check, not a systematic review. "I did not find X" is not evidence that X does not
  exist. **Nothing here establishes novelty; it only shows which claims are already taken.**
- The full text of every paper you cite in a write-up still needs to be read by you.

## Verdict in one paragraph

None of the four planned studies is a novel algorithm, and two of them are partly done already. What is
still defensible is **empirical and applied**: (1) a released, licensed, human-reviewed evaluation set for
grounded QA over mixed real-world PDFs (papers, standards reports, contracts) that includes unanswerable
and near-miss questions; (2) a measurement of which citation verifier is good enough, and at what cost,
on those documents; (3) a measurement of how far a cheap retrieval-score abstention gate gets compared
with an LLM sufficiency check. These should be framed as replication and extension, not as new methods.

## Prior work by research question

### RQ1: citation fidelity and post-hoc verification

| Work | What it establishes | Status |
|---|---|---|
| [AIS, Rashkin et al. 2021](https://arxiv.org/abs/2112.12870) | The "attributable to identified sources" framework and human annotation protocol | verified abstract |
| [ALCE, Gao et al. 2023](https://arxiv.org/abs/2305.14627) | First automatic benchmark for citation quality (citation precision and recall via NLI) | verified abstract |
| [AttributionBench, Li et al. 2024](https://arxiv.org/abs/2402.15089) | Automatic attribution evaluation is hard; even fine-tuned GPT-3.5 reaches about 80% macro-F1 (binary) | verified abstract |
| [MiniCheck, Tang et al. 2024](https://arxiv.org/abs/2404.10774) | A 770M fact-checker claims GPT-4-level grounding checks at about 400x lower cost | verified abstract |
| [CiteEval, Xu et al. 2025](https://arxiv.org/abs/2506.01829) | Argues NLI "supports / does not support" is a weak proxy; judge each citation against the full retrieval context | verified abstract |
| [Generation-time vs post-hoc citation, Saxena et al. 2025](https://arxiv.org/abs/2509.21557) | **Directly overlaps RQ1.** Compares citing during generation (G-Cite) with drafting then adding or verifying citations (P-Cite) on four attribution datasets. Finds P-Cite gives higher coverage with competitive correctness, and recommends a "retrieval-centric, P-Cite-first" approach | verified abstract |
| [Wallat et al. 2024, correctness is not faithfulness](https://arxiv.org/abs/2412.18004) | A citation can be correct yet unfaithful (post-rationalised); up to 57% of citations lacked faithfulness in their setup | verified abstract |
| [Khan and Bhuyan 2026](https://arxiv.org/abs/2609.23053) | About 1 in 7 citations unfaithful on Wikipedia questions; RLVR training does not fix it | verified abstract (preprint) |
| [Ding et al. 2026, do attribution metrics transfer?](https://arxiv.org/abs/2606.23915) | No audited scorer (including MiniCheck) transfers across datasets: an NLI scorer scores AUROC 0.90 on short claims and 0.53 (chance) on long-form. An LLM judge avoids the collapse but is about 100x costlier and non-deterministic. Conclusion: validate the metric on the target dataset | verified abstract (preprint) |
| [Leung et al. 2026, frontier model as citation verifier?](https://arxiv.org/abs/2607.08700) | Studies how capable and how biased an LLM citation judge must be (8 judges, 3 families) | abstract partly read (preprint) |
| [Schreieder et al. 2025 survey](https://arxiv.org/abs/2508.15396) | 134 papers and 300 metrics on evidence-based generation; field is fragmented | verified abstract |

**Assessment.** The comparison "post-hoc verification vs prompt-only citing" is **already published in
general form** (Saxena et al.). RQ1 as written cannot be claimed as new. What remains open (to the extent
this search can tell): (a) whether those findings hold on **user-supplied PDFs of different kinds** with
parser noise, contracts and standards; (b) **which verifier** to use: the evidence is split (MiniCheck says
cheap models suffice; Ding et al. says no scorer is reliably transferable), so a measurement on a new
document type is informative either way; (c) the **cost and quality trade-off** for a self-hosted app.

**Hard limit that must be stated in any write-up.** A post-hoc verifier checks citation *correctness*
(does the cited passage support the claim). It cannot show citation *faithfulness* (whether the model used
that passage). Wallat et al. show the two differ. Do not describe verified citations as faithful.

### RQ2: calibrated abstention

| Work | What it establishes | Status |
|---|---|---|
| [Sufficient Context, Joren et al. (ICLR 2025)](https://arxiv.org/abs/2411.06037) | **Closest prior art.** Defines "sufficient context" with an LLM autorater. Strong models often answer instead of abstaining when context is insufficient. A selective-generation method using it raises the correct fraction among answered questions by 2 to 10% | verified abstract |
| [AbstentionBench, Kirichenko et al. 2025](https://arxiv.org/abs/2506.09038) | Abstention is unsolved across 20 datasets; reasoning fine-tuning degrades it (24% average drop); a good system prompt helps but does not fix it | verified abstract |
| [DeclineCraft 2026](https://arxiv.org/abs/2610.28340) | RAG abstention benchmark with unanswerable questions built after a corpus cut-off and audits of parametric exposure; abstention rises with single-shot retrieval | verified abstract (preprint) |
| [Kochergin and Konovalov 2026](https://arxiv.org/abs/2610.40966) | Deriving "answerable" from relevance judgments distorts abstention scores in conversational RAG | verified abstract (preprint) |
| [Self-RAG 2023](https://arxiv.org/abs/2310.11511) | Learns when to retrieve and critique its own output | verified abstract |

**Assessment.** "When should a RAG system decline" is well covered, and the LLM-autorater route is the
published one. Open space is narrow: a **cheap retrieval-score gate** (which this project ships) compared
with a sufficiency autorater on **near-miss questions over real documents**. Near-misses are where a score
threshold should fail, so the interesting result may well be a negative one. Two design consequences:
label answerability by **human reading of the document** (as `eval/` does), not from retrieval judgments
(Kochergin and Konovalov); and run a **closed-book control** to exclude questions answerable from model
memory (DeclineCraft audits the same issue). Some GitHub projects report weak retrieval-score thresholds;
those are informal single-run repositories and are not relied on here.

### RQ3: structure-aware chunking (optional)

| Work | What it establishes | Status |
|---|---|---|
| [PDF parsing and chunking for financial QA, 2026](https://arxiv.org/abs/2604.12047) | Parser-by-chunker study; per a search summary, simple context-aware splits stay competitive and structure-aware chunkers trail by 1 to 5 MRR points | abstract partly read; numbers *(search summary only)* |
| [LegalBench-RAG 2024](https://arxiv.org/abs/2408.10343) | Retrieval benchmark for legal text spans, built over CUAD, ContractNLI, M&A and PrivacyQA (6,858 query-answer pairs) | verified abstract |

**Assessment.** Low expected value. Existing evidence already says structure-aware chunking does not
reliably win, and LegalBench-RAG already supplies a retrieval benchmark on CUAD contracts (check its
licence before reuse). Recommendation: **drop RQ3 as a research claim.** Optionally use LegalBench-RAG-mini
as an external sanity check of retrieval.

### RQ4: prompt-injection robustness

| Work | What it establishes | Status |
|---|---|---|
| [Greshake et al. 2023](https://arxiv.org/abs/2302.12173) | Introduces indirect prompt injection against LLM-integrated applications | verified abstract |
| [BIPIA, Yi et al. 2023](https://arxiv.org/abs/2312.14197) | First indirect-injection benchmark; all tested models vulnerable; black-box defences help but do not stop it | verified abstract |
| [Spotlighting, Hines et al. 2024](https://arxiv.org/abs/2403.14720) | Delimiting, datamarking and encoding of untrusted text; attack success falls from over 50% to under 2% on GPT-family models | verified abstract |
| [PoisonedRAG, Zou et al. 2024](https://arxiv.org/abs/2402.07867) | Knowledge-corruption attacks on RAG knowledge bases | verified abstract |

**Assessment.** There is no research gap here, and **our current defence is the weakest variant in the
literature**: Citewell delimits untrusted text and removes look-alike tags, which is spotlighting's
"delimiting" variant. The spotlighting authors report that datamarking and encoding are stronger and do
not recommend delimiting alone *(recommendation as summarised by search; confirm in the full paper)*. A
search-summary mention that adaptive attacks reach over 95% success against spotlighting is
**unverified** and should be checked before use. Our own 12-attack result (12 of 12 resisted) used mild,
static attacks on one model and must not be presented as robustness evidence. Recommendation: treat this
as **engineering hardening, not a research question**; add datamarking and evaluate on a BIPIA subset so
results are comparable (check BIPIA's licence).

### Cross-cutting: evaluation validity

| Work | Relevance | Status |
|---|---|---|
| [Chen et al. 2025, do evaluators prefer themselves](https://arxiv.org/abs/2504.03846) | Self-preference of LLM judges; separates harmful bias from real quality differences | verified abstract |
| [Yang et al. 2026, self-preference bias](https://arxiv.org/abs/2604.22891) | Automated way to quantify and mitigate self-preference of judges | verified abstract (preprint) |
| [Play Favorites 2025](https://arxiv.org/abs/2508.06709) | Same-family judge bias measured against an independent judge | *(search summary only)* |
| [RAGAS](https://arxiv.org/abs/2309.15217) and [ARES](https://arxiv.org/abs/2311.09476) | Reference-free RAG evaluation frameworks with LLM judges | verified abstracts |
| [CUAD](https://arxiv.org/abs/2103.06268) | The contract corpus used in `eval/` (CC BY 4.0) | verified abstract |

Design consequence: the verifier and any LLM judge must be **a different model family from the generator**,
and judge outputs must be checked against your human labels (RAGAS and ARES-style scores are not ground
truth).

### Existing tools

A search for published citation-accuracy studies of consumer document tools (for example NotebookLM)
found none. Several open-source projects only check that a citation's ID or quote exists, not that it
supports the claim *(from project READMEs; not independently checked)*. "Citation exists" versus
"citation supports" is therefore a real distinction in practice, but it is not a research result.

## Revised research plan

| | Original | Revised |
|---|---|---|
| **RQ1** | Does post-hoc verification beat prompt-only citing? | **Replication and extension** of Saxena et al. on user-supplied PDFs of three kinds. Compare inline citing against inline citing plus verify-and-flag, and compare **verifiers** (LLM judge from another family vs MiniCheck vs a generic NLI model) on citation precision, recall, cost and latency. State the correctness-not-faithfulness limit. |
| **RQ2** | Threshold vs prompt vs NLI abstention | Retrieval-score gate vs sufficient-context autorater vs both, on answerable, unanswerable and near-miss questions. Report AUROC, risk-coverage and calibration error, with a closed-book control. Expect the gate to fail on near-misses. |
| **RQ3** | Structure-aware chunking | Dropped as a research claim. |
| **RQ4** | Injection defences | Demoted to engineering: datamarking plus a BIPIA-subset check. No novelty claim. |

**What the current dataset can and cannot support.** The questions, gold answers and evidence quotes
support RQ2 (answerability) and retrieval and answer-correctness metrics. **RQ1 needs a second label
layer that does not exist yet:** human judgments of whether each claim in a *generated* answer is
supported by its *cited* chunk. A cheap automated proxy is available (does the cited chunk contain the
gold evidence quote?) but it measures overlap with gold, not support. Plan for about 200 to 300 claim
judgments from system outputs, labelled by you, with a blind re-label for self-agreement.

## Open items for you

1. Read in full: Saxena et al. (2509.21557), Joren et al. (2411.06037), Ding et al. (2606.23915) and
   MiniCheck. These three set the baseline your contribution must be compared to.
2. Decide whether you accept the narrower, replication-style framing. It is smaller than "novel method"
   but defensible and measurable.
3. Check licences before reuse: BIPIA, LegalBench-RAG, LLM-AggreFact.
