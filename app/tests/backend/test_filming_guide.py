"""Job 9 (DECISIONS.md D-101): the filming guide, docs/FILMING_GUIDE.md. Plain English with short sentences (Flesch-Kincaid
grade at most 8, the counter of app/tests/frontend/a11y/readability.py), at most one screen per section (10 short lines), the
content the brief asks for, and no claim that any of it has been validated. The wording lint (test_wording_lint.py) scans
the same lines. Served as written by GET /api/filming-guide."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GUIDE = REPO / "docs" / "FILMING_GUIDE.md"
MAX_FK, MAX_LINES = 8.0, 10           # no literature source: engineering choices (D-101); the app overall reads at about FK 5


def _readability():
    spec = importlib.util.spec_from_file_location("readability", REPO / "app/tests/frontend/a11y/readability.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sections() -> dict[str, list[str]]:
    out, cur = {"_intro": []}, "_intro"
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("## "):
            cur = line[3:].strip()
            out[cur] = []
        elif line and not line.startswith("# "):
            out[cur].append(re.sub(r"^- (\[ \] )?", "", line))
    return out


def guide_lines() -> list[str]:
    return [t for v in sections().values() for t in v]


def test_endpoint_serves_the_file_as_written(client):
    r = client.get("/api/filming-guide")
    assert r.status_code == 200 and r.json()["markdown"] == GUIDE.read_text(encoding="utf-8")
    assert r.json()["source"] == "docs/FILMING_GUIDE.md"


def test_one_screen_per_section_and_a_short_checklist():
    s = sections()
    assert list(s)[1:] == ["Same phone settings every time", "Camera in one place", "What to have in frame", "Start and light",
                           "Filming session list"]
    for name, lines in s.items():
        assert len(lines) <= MAX_LINES, f"{name}: {len(lines)} lines"
    assert len(re.findall(r"^- \[ \] ", GUIDE.read_text(), re.M)) == 9


def test_reading_grade_in_range():
    rd = _readability()
    sents = rd.sentences("\n".join(t if t.endswith((".", "?", "!")) else t + "." for t in guide_lines()))
    grade = rd.fk(sents)
    assert grade is not None and grade <= MAX_FK, f"FK grade {grade:.1f}"
    for sent in sents:
        assert len(rd.words(sent)) <= 20, sent


def test_content_the_brief_asks_for():
    t = GUIDE.read_text(encoding="utf-8").lower()
    for need in ("same frame rate", "same resolution", "do not zoom", "stabilisation", "same spot", "keep the camera still",
                 "tripod", "whole wall", "the climber, all the time", "5 seconds of empty wall", "one climber only",
                 "plenty of even light", "towards a window",
                 # the session list
                 "tripod not moved", "tripod moved", "pause of 3 seconds or more", "small, low start hold", "overhang or with volumes",
                 "filmed by hand", "10 seconds of standing still", "three repeats in a row", "consent recorded for each person"):
        assert need in t, need


def test_no_claim_of_validation():
    t = GUIDE.read_text(encoding="utf-8")
    assert "None of this has been tested as a rule" in t
    for line in guide_lines():
        assert not re.search(r"\b(validated|proven|proves|accurate|guarantee[sd]?)\b", line, re.I), line
