"""Wording lint (second overnight run, phase 1): one test that scans every user-facing string of the app for
(a) jargon (z-score, LDLJ, tier, pelvis, CoM), (b) evaluative words that D-010 and D-015 keep out of the product
(good, bad, better, worse, skill, efficient, improve and their forms), and (c) the other words for an idea that the
glossary (app/config/glossary.json) names, so the app uses one word per idea.

User-facing strings are: the plain fields of the measure catalogue and the glossary (never the 'technical' fields,
which are shown only behind 'Technical wording'), the input-check labels, and the string literals of the front end
(app/frontend/js) and of the back-end modules that write messages, checks or the PDF (app/backend/*.py, docstrings
and comments left out). A literal counts as text when it starts with a capital letter or contains a space; ids, CSS,
selectors and paths are skipped. Not a proof: a string built from pieces is checked piece by piece."""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
GLOSSARY = json.loads((APP / "config/glossary.json").read_text())
CATALOGUE = json.loads((APP / "config/measure_catalogue.json").read_text())


def _js_strings(src: str) -> list[str]:
    """String literals of a JS file (quotes and the literal parts of template strings), comments removed."""
    out, i, n = [], 0, len(src)
    prev = ""                      # last significant character, to tell a regex literal from a division
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            i = src.find("\n", i); i = n if i < 0 else i; continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        if c == "/" and prev in "(,=:[!&|?{};+" :      # regex literal: skip to its unescaped closing slash
            j, cls = i + 1, False
            while j < n and (src[j] != "/" or cls):
                if src[j] == "\\": j += 1
                elif src[j] == "[": cls = True
                elif src[j] == "]": cls = False
                j += 1
            i = j + 1; prev = "x"; continue
        if c in "'\"`":
            j, buf, depth = i + 1, [], 0
            while j < n:
                d = src[j]
                if d == "\\": buf.append(src[j:j + 2]); j += 2; continue
                if c == "`" and src.startswith("${", j):
                    out.append("".join(buf)); buf = []; depth = 1; j += 2
                    while j < n and depth:
                        depth += {"{": 1, "}": -1}.get(src[j], 0); j += 1
                    continue
                if d == c: break
                buf.append(d); j += 1
            out.append("".join(buf)); i = j + 1; prev = "x"; continue
        if not c.isspace():
            prev = c
        i += 1
    return out


def _py_strings(src: str) -> list[str]:
    """String constants of a Python module, docstrings left out; f-strings give their literal parts."""
    tree = ast.parse(src)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docs.add(id(first.value))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


SKIP = re.compile(r"var\(--|^[.#\[]|^/|^https?:|^[a-z0-9_.\-/]+$|^\s*$|[{};]\s*$|^M\d|^\w+=")


def _is_text(s: str) -> bool:
    s = s.strip()
    if len(s) < 2 or not re.search(r"[A-Za-z]", s) or SKIP.search(s):
        return False
    return s[0].isupper() or " " in s


def _user_strings() -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for m in CATALOGUE["measures"]:
        for k in ("label", "unit", "what_it_is", "why_you_might_care", "cannot_say"):
            out.append((f"catalogue {m['id']}.{k}", m.get(k) or ""))
    for g in CATALOGUE.get("groups", []):
        out.append((f"catalogue group {g['id']}.title", g["title"]))
        out += [(f"catalogue group {g['id']}", e["text"]) for e in g["explanation"]]
    out += [(f"catalogue tag {t['id']}", t["label"] + ". " + t["meaning"]) for t in CATALOGUE["tags"]]
    out.append(("catalogue zero_note", CATALOGUE.get("zero_note", "")))
    out += [(f"glossary {t['word']}", t["word"] + ". " + t["means"]) for t in GLOSSARY["terms"]]
    out += [(f"glossary state {s['id']}", s["name"] + ". " + s["means"]) for s in GLOSSARY["states"]]
    for f in sorted((APP / "frontend/js").rglob("*.js")):
        out += [(str(f.relative_to(APP)), s) for s in _js_strings(f.read_text()) if _is_text(s)]
    for f in sorted((APP / "backend").glob("*.py")):
        out += [(str(f.relative_to(APP)), s) for s in _py_strings(f.read_text()) if _is_text(s)]
    return out


def _patterns() -> list[tuple[str, re.Pattern]]:
    pats = [("jargon", re.compile(r"\bz[- ]?scores?\b", re.I)), ("jargon", re.compile(r"\bLDLJ\b", re.I)),
            ("jargon", re.compile(r"\btiers?\b", re.I)), ("jargon", re.compile(r"\bpelvi(s|c)\b", re.I)),
            ("jargon", re.compile(r"\bCoM\b"))]                                   # CoM: case matters ('com' in ids)
    pats += [("evaluative (D-010, D-015)", re.compile(rf"\b{re.escape(w)}\b", re.I)) for w in GLOSSARY["evaluative"]]
    for t in GLOSSARY["terms"]:
        pats += [(f"say '{t['word']}' (glossary)", re.compile(rf"\b{re.escape(a)}\b", re.I if a != "CoM" else 0)) for a in t["avoid"]]
    return pats


def test_user_facing_text_has_no_jargon_no_evaluative_words_and_one_word_per_idea():
    strings = _user_strings()
    assert len(strings) > 200, "the scan found too few strings; the extractor is broken"
    hits = [f"{where}: {why}: {text!r}" for where, text in strings for why, pat in _patterns() if pat.search(text)]
    assert not hits, "\n".join(hits)


def test_timeline_state_names_match_the_glossary():
    """The front end's lane names (frames.js STATE_LANES) are the glossary's draft names, in the classifier's order."""
    src = (APP / "frontend/js/frames.js").read_text()
    lanes = re.findall(r"\['(\w+)', '([^']+)'\]", src[src.index("STATE_LANES"):src.index("];", src.index("STATE_LANES"))])
    assert lanes == [(s["id"], s["name"]) for s in GLOSSARY["states"]]
