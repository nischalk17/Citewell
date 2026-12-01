"""Build eval/documents/scanned-control.pdf: three pages of NIST SP 800-218 rasterised to images.

The result has no text layer, so Citewell must reject it ("No text could be extracted") until OCR is
implemented. Needs PyMuPDF, which is deliberately NOT a project dependency:

    pip install pymupdf
    python eval/scripts/make_scanned_control.py
"""

import hashlib
import json
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "documents" / "report-nist-ssdf.pdf"
OUT = ROOT / "documents" / "scanned-control.pdf"
PAGES = [6, 7, 8]  # 0-based page indexes with plenty of body text


def main() -> None:
    src = fitz.open(SRC)
    out = fitz.open()
    for i in PAGES:
        pix = src[i].get_pixmap(dpi=110)
        page = out.new_page(width=src[i].rect.width, height=src[i].rect.height)
        page.insert_image(page.rect, stream=pix.tobytes("jpeg"))
    out.save(OUT)
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    print("wrote", OUT, digest[:12])

    manifest_path = ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["controls"][0]["sha256"] = digest
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
