"""Download the evaluation documents listed in eval/manifest.json and verify their checksums.

    python eval/scripts/fetch_documents.py          # download missing files, verify sha256
    python eval/scripts/fetch_documents.py --pin    # also record sha256 for entries that lack one

Third-party PDFs are not committed to git; this script rebuilds eval/documents/ reproducibly.
The CUAD archive (about 106 MB) is downloaded once into eval/documents/.cache/ and reused.
"""

import argparse
import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "manifest.json"
DOCS = ROOT / "documents"
CACHE = DOCS / ".cache"
UA = "citewell-eval-research/0.1"


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pin", action="store_true", help="write sha256 for entries that lack one")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    DOCS.mkdir(exist_ok=True)
    problems = 0
    for doc in manifest["documents"]:
        dest = DOCS / doc["file"]
        if not dest.exists():
            print(f"fetching {doc['id']}")
            if "zip_member" in doc:
                archive = CACHE / "CUAD_v1.zip"
                if not archive.exists():
                    print("  downloading CUAD archive (~106 MB, once)")
                    download(doc["url"], archive)
                with zipfile.ZipFile(archive) as z:
                    dest.write_bytes(z.read(doc["zip_member"]))
            else:
                download(doc["url"], dest)
        digest = sha256(dest)
        if not doc["sha256"]:
            if args.pin:
                doc["sha256"] = digest
            else:
                print(f"  WARNING {doc['id']}: no pinned checksum (run with --pin)")
        elif doc["sha256"] != digest:
            print(f"  MISMATCH {doc['id']}: expected {doc['sha256'][:12]}..., got {digest[:12]}...")
            problems += 1

    if args.pin:
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("manifest updated with checksums")
    print("controls: build with eval/scripts/make_scanned_control.py (needs `pip install pymupdf`)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
