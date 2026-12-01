"""Terminal review tool: you are the annotator. Run it yourself; it needs a real terminal.

    python eval/scripts/review.py                 # review drafts -> writes eval/annotations/reviewed.jsonl
    python eval/scripts/review.py --retest 0.25   # LATER (about a week on): blind re-label of a random subset

For each item you see the question, the proposed answer and the evidence quote with its page, so you can
open the PDF at that page and judge whether the quote really supports the answer. Keys:
    a  accept as shown        r  reject         e  edit question/answer, then accept
    s  skip for now           n  add a note     q  save and quit
Progress is saved after every decision; re-running resumes where you stopped.

Review checklist (see eval/GUIDELINES.md): answerable = the document alone answers it, unambiguously;
unanswerable = the document does not answer it anywhere (search before accepting!); near_miss = same
vocabulary as the document but the asked-for detail is absent.
"""

import argparse
import random
import sys
import textwrap
from datetime import datetime, timezone

import annotations as A

DRAFT = A.ANNOT / "draft.jsonl"
REVIEWED = A.ANNOT / "reviewed.jsonl"
RETEST = A.ANNOT / "retest.jsonl"


def show(item: dict) -> None:
    print("\n" + "=" * 78)
    print(f"{item['qid']}   [{item['type']}]   {item.get('category', '')}")
    print(textwrap.fill("Q: " + item["question"], 78))
    if item["type"] == "answerable":
        print(textwrap.fill("A: " + (item["answer"] or ""), 78))
        for ev in item["evidence"]:
            print(f"\nEvidence (page {ev['page']}):")
            print(textwrap.indent(textwrap.fill(ev["quote"], 74), "  > "))
    for note in item.get("auto_notes", []):
        print("\n!! " + note)
    if item["type"] != "answerable":
        print("\n(Search the document for the answer before accepting. PDFs are in eval/documents/.)")


def edit(item: dict) -> None:
    q = input(f"question [{item['question']}]: ").strip()
    if q:
        item["question"] = q
    if item["type"] == "answerable":
        a = input(f"answer [{item['answer']}]: ").strip()
        if a:
            item["answer"] = a


def label_loop(items: list[dict], save) -> None:
    for item in items:
        if item["status"] != "draft":
            continue
        show(item)
        while True:
            key = input("[a]ccept [r]eject [e]dit [s]kip [n]ote [q]uit > ").strip().lower()
            if key == "n":
                item["notes"] = input("note: ").strip()
                continue
            if key == "e":
                edit(item)
                key = "a"
            if key in ("a", "r"):
                item["status"] = "accepted" if key == "a" else "rejected"
                item["reviewed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                save()
                break
            if key == "s":
                break
            if key == "q":
                save()
                sys.exit(0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--retest", type=float, metavar="FRACTION", help="blind re-label of this fraction")
    args = ap.parse_args()

    if args.retest:
        reviewed = [i for i in A.read_jsonl(REVIEWED) if i["status"] in ("accepted", "rejected")]
        if not reviewed:
            print("Nothing reviewed yet.")
            return 1
        random.Random(20261201).shuffle(reviewed)  # fixed seed: the same subset every time
        subset = reviewed[: max(1, round(len(reviewed) * args.retest))]
        done = {i["qid"]: i for i in A.read_jsonl(RETEST)}
        blind = []
        for orig in subset:
            fresh = dict(orig)
            fresh["status"] = "draft"  # hide your earlier decision
            blind.append(done.get(orig["qid"], fresh))
        print(f"Re-labelling {len(blind)} items blind. Do not look at your earlier decisions.")
        label_loop(blind, lambda: A.write_jsonl(RETEST, blind))
        return 0

    source = A.read_jsonl(REVIEWED) or A.read_jsonl(DRAFT)
    if not source:
        print("No drafts found. Run draft_questions.py first.")
        return 1
    # Look at auto-flagged negatives first: they are the likeliest to be wrong.
    source.sort(key=lambda i: (i["status"] != "draft", not i.get("auto_notes"), i["qid"]))
    pending = sum(i["status"] == "draft" for i in source)
    print(f"{pending} items to review of {len(source)}.")
    label_loop(source, lambda: A.write_jsonl(REVIEWED, source))
    print(A.summarize(source))
    return 0


if __name__ == "__main__":
    sys.exit(main())
