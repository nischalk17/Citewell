"""Claim-level verification: does each cited passage actually support the claim citing it?

This is the mechanism behind research question RQ1. The `Verifier` interface lets an LLM judge
(implemented here) and, later, an NLI model be compared on equal terms.
"""

import re
from dataclasses import dataclass
from typing import Protocol

from .llm import LLM
from .prompts import build_verify_prompt
from .retrieval import RetrievedChunk

CITE_RE = re.compile(r"\[(\d+)\]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")

SUPPORTED, UNSUPPORTED, UNCITED = "supported", "unsupported", "uncited"


@dataclass(frozen=True)
class ClaimResult:
    text: str
    citations: tuple[int, ...]  # 1-based indexes into the sources
    status: str  # supported | unsupported | uncited


class Verifier(Protocol):
    def supports(self, claim: str, evidence: list[str]) -> bool: ...


class LLMVerifier:
    def __init__(self, llm: LLM):
        self.llm = llm

    def supports(self, claim: str, evidence: list[str]) -> bool:
        verdict = self.llm.generate(build_verify_prompt(claim, evidence)).strip().upper()
        return verdict.startswith("SUPPORTED")


def parse_citations(text: str, n_sources: int) -> list[int]:
    """Valid, de-duplicated citation numbers in order of first appearance."""
    seen: list[int] = []
    for m in CITE_RE.finditer(text):
        n = int(m.group(1))
        if 1 <= n <= n_sources and n not in seen:
            seen.append(n)
    return seen


def split_claims(answer: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(answer) if s.strip()]


def verify_answer(
    answer: str, sources: list[RetrievedChunk], verifier: Verifier, max_claims: int
) -> list[ClaimResult]:
    results: list[ClaimResult] = []
    for sentence in split_claims(answer)[:max_claims]:
        text = re.sub(r"\s+([.!?,;:])", r"\1", CITE_RE.sub("", sentence)).strip()
        if not text:
            continue
        cites = parse_citations(sentence, len(sources))
        if not cites:
            results.append(ClaimResult(text, (), UNCITED))
            continue
        ok = verifier.supports(text, [sources[i - 1].text for i in cites])
        results.append(ClaimResult(text, tuple(cites), SUPPORTED if ok else UNSUPPORTED))
    return results
