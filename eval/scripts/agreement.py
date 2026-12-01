"""Test-retest agreement for a single annotator: compare reviewed.jsonl with retest.jsonl.

    python eval/scripts/agreement.py

Reports Cohen's kappa on accept/reject. Because there is one annotator this measures SELF-consistency
(intra-annotator reliability), not inter-annotator agreement; the write-up must say so.
"""

import sys

import annotations as A


def main() -> int:
    first = {i["qid"]: i for i in A.read_jsonl(A.ANNOT / "reviewed.jsonl")}
    second = {i["qid"]: i for i in A.read_jsonl(A.ANNOT / "retest.jsonl") if i["status"] != "draft"}
    common = sorted(set(first) & set(second))
    if len(common) < 10:
        print(f"Only {len(common)} re-labelled items; need at least 10 for a meaningful estimate.")
        return 1
    a = [first[q]["status"] for q in common]
    b = [second[q]["status"] for q in common]
    kappa = A.cohens_kappa(a, b)
    agree = sum(x == y for x, y in zip(a, b, strict=True))
    print(f"{len(common)} items re-labelled; raw agreement {agree}/{len(common)} = {agree / len(common):.2%}")
    print("Cohen's kappa:", "undefined (no variation in labels)" if kappa is None else f"{kappa:.3f}")
    changed = [q for q, x, y in zip(common, a, b, strict=True) if x != y]
    if changed:
        print("Items whose decision changed (re-examine their wording):", ", ".join(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
