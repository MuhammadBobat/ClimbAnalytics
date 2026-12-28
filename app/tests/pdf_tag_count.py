"""Status-word count in the clip PDF (ui-tidy-1228; not a test). Builds the PDF of one synthetic clip, without and with a
corrected start and end (1.2 s to 8.5 s), in a scratch folder under /tmp, and counts status words on page 1 and in the
whole report (mutool text). Usage: python app/tests/pdf_tag_count.py [out-prefix]"""
import re, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "app/tests/backend")]
from app.backend import corrections, pdf_report
from test_tips import _pelvis_path, write_clip
WORDS = ["Exploratory", "Unvalidated", "Draft", "Available", "Reference", "Not available", "Corrected by you", "corrected by you", "Marked"]
root = Path(tempfile.mkdtemp(prefix="ui_tidy_pdf_", dir="/tmp"))
(root / "clips").mkdir()
for corr in (False, True):
    d = write_clip(root, f"c_0000aa0{int(corr)}", _pelvis_path(), name="SYNTH.MOV")
    if corr:
        corrections.save_part(d, "window", {"start_s": 1.2, "end_s": 8.5})
    pdf = pdf_report.build_for_clip(d)
    pages = subprocess.run(["mutool", "draw", "-q", "-F", "txt", "-o", "-", str(pdf)], capture_output=True, text=True).stdout.split("\f")
    txt = " ".join(" ".join(pages).split())
    p1 = " ".join(pages[0].split())
    cnt = {w: len(re.findall(r"\b" + re.escape(w) + r"\b", txt)) for w in WORDS}
    cnt1 = {w: len(re.findall(r"\b" + re.escape(w) + r"\b", p1)) for w in WORDS}
    print("corrected" if corr else "plain", "pages", len([p for p in pages if p.strip()]), "whole:", {k: v for k, v in cnt.items() if v}, "page1:", {k: v for k, v in cnt1.items() if v})
    if len(sys.argv) > 1:
        Path(sys.argv[1] + ("_corr" if corr else "_plain") + ".txt").write_text("\n\f\n".join(pages))
print(root)
