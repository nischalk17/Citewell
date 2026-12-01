"""Validate eval/annotations/*.jsonl against the corpus. Exit code 1 if any item is invalid.

python eval/scripts/validate_annotations.py [file.jsonl ...]
"""

import sys

import annotations as A


def main(argv: list[str]) -> int:
    paths = [A.ANNOT / p for p in argv] if argv else sorted(A.ANNOT.glob("*.jsonl"))
    pages_by_doc = {d: A.load_pages(d) for d in A.doc_ids() if (A.DOCS / f"{d}.pdf").exists()}
    bad = 0
    for path in paths:
        items = A.read_jsonl(path)
        seen: set[str] = set()
        for item in items:
            errs = A.validate_item(item, pages_by_doc)
            if item.get("qid") in seen:
                errs.append("duplicate qid")
            seen.add(item.get("qid", ""))
            if errs:
                bad += 1
                print(f"{path.name}:{item.get('qid')}: " + "; ".join(errs))
        print(f"\n{path.name}\n{A.summarize(items)}")
    print(f"\n{bad} invalid item(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
