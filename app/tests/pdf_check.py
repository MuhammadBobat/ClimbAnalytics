"""PDF layout check (second overnight run, phase 2). Not a test: prints a report and exits 1 if a problem is found.

For one PDF: (1) renders every page to PNG with mutool (to look at), (2) extracts the text of every page with pypdf,
(3) reads mutool's structured-text layout (line boxes) and flags text that runs outside the page or into the page margin
band (clipped), and pairs of text lines whose boxes overlap (overlapping text), (4) counts image objects (must be 0: no
video frame or any image in the report).
Usage: python app/tests/pdf_check.py report.pdf out_dir
"""
from __future__ import annotations

import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def lines_of(pdf: Path) -> list[dict]:
    xml = subprocess.run(["mutool", "draw", "-q", "-F", "stext", "-o", "-", str(pdf)], capture_output=True, text=True, check=True).stdout
    root = ET.fromstring(xml)
    out = []
    for pi, page in enumerate(root.iter("page"), 1):
        pw, ph = float(page.get("width")), float(page.get("height"))
        for bi, block in enumerate(page.iter("block")):
            for line in block.iter("line"):
                x0, y0, x1, y1 = map(float, line.get("bbox").split())
                text = "".join(ch.get("c", "") for ch in line.iter("char"))
                if text.strip():
                    out.append({"page": pi, "block": bi, "box": (x0, y0, x1, y1), "text": text, "pw": pw, "ph": ph})
    return out


def overlap(a, b) -> float:
    """Intersection area as a share of the smaller box."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1e-9
    return ix * iy / small


def main(pdf: Path, out: Path) -> int:
    from pypdf import PdfReader
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["mutool", "draw", "-q", "-r", "80", "-o", str(out / "page%d.png"), str(pdf)], check=True)
    r = PdfReader(str(pdf))
    images = sum(len(p.images) for p in r.pages)
    words = [len(p.extract_text().split()) for p in r.pages]
    problems = []
    L = lines_of(pdf)
    for ln in L:                                     # clipped: outside the page, or inside the 5 pt edge band
        x0, y0, x1, y1 = ln["box"]
        if x0 < 5 or y0 < 5 or x1 > ln["pw"] - 5 or y1 > ln["ph"] - 5:
            problems.append(f"page {ln['page']}: text at the page edge or outside it: {ln['text'][:60]!r} {ln['box']}")
    for i, a in enumerate(L):                        # overlapping: two text lines whose boxes share more than 25% of the smaller
        for b in L[i + 1:]:
            if a["page"] == b["page"] and overlap(a["box"], b["box"]) > 0.25:
                problems.append(f"page {a['page']}: overlapping text: {a['text'][:40]!r} and {b['text'][:40]!r}")
    print(f"{pdf}: {len(r.pages)} pages, words per page {words}, images {images}, text lines {len(L)}")
    if images:
        problems.append(f"{images} image object(s): the report must contain none")
    for p in problems:
        print("PROBLEM", p)
    print("no layout problem found" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
