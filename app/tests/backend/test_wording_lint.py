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


# Tips job (phase 6): the user-facing strings of the two new wording files. Internal fields (ids, triggers, measure ids,
# decision ids, evidence notes, cut-off records, hidden-rule notes) are not shown to the user and are not scanned.
TIPS = json.loads((APP / "config/tips.json").read_text())
OBS = json.loads((APP / "config/observations.json").read_text())
TIP_FIELDS = ("title", "saw", "try", "limits", "label")


def _tips_strings() -> list[tuple[str, str]]:
    out = [(f"tips.json {k}", TIPS[k]) for k in ("section_title", "section_note", "empty_text", "more_label")]
    out += [(f"tips.json labels.{k}", v) for k, v in TIPS["labels"].items()]
    out += [(f"tips.json evidence_labels.{k}", v["text"]) for k, v in TIPS["evidence_labels"].items()]
    for r in TIPS["rules"]:
        out += [(f"tips.json {r['id']}.{k}", r[k]) for k in TIP_FIELDS if isinstance(r.get(k), str)]
        out += [(f"tips.json {r['id']}.compare.{k}", v) for k, v in (r.get("compare") or {}).items() if k != "practice_from"]
        for item, it in (r.get("items") or {}).items():
            out += [(f"tips.json {r['id']}.items.{item}.{k}", it[k]) for k in TIP_FIELDS if isinstance(it.get(k), str)]
    return out


def _obs_strings() -> list[tuple[str, str]]:
    out = [(f"observations.json {k}", v) for k, v in OBS.items() if not k.startswith("_") and isinstance(v, str)]
    return out + [(f"observations.json part_names.{k}", v) for k, v in OBS["part_names"].items()]


def _warning_strings() -> list[tuple[str, str]]:
    """Tips follow-up (OD-39): the body-point warning wording and the catalogue's note on the hidden pause group."""
    B = json.loads((APP / "config/body_point_warning.json").read_text())
    out = [(f"body_point_warning.json {k}", B[k]) for k in ("label", "detail")]
    return out + [(f"catalogue group {g['id']}.hidden_note", g["hidden_note"]) for g in CATALOGUE["groups"] if g.get("hidden_note")]


def _guide_strings() -> list[tuple[str, str]]:
    """Job 9 (D-101): every line of the filming guide (docs/FILMING_GUIDE.md), shown on first use and on the Method page."""
    from test_filming_guide import guide_lines
    return [("docs/FILMING_GUIDE.md", t) for t in guide_lines()]


def _user_strings() -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = _tips_strings() + _obs_strings() + _warning_strings() + _guide_strings()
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
    # the comparison's first 'always' sentence (given word for word in the job 3 brief; it says a difference does NOT show
    # 'better') is the one string allowed an evaluative word; see test_no_judgement_words_in_user_text_or_comparison_wording
    fixed = set(json.loads((APP / "config/comparison_wording.json").read_text())["always"][:1])
    hits = [f"{where}: {why}: {text!r}" for where, text in strings if text not in fixed for why, pat in _patterns() if pat.search(text)]
    assert not hits, "\n".join(hits)


def test_timeline_state_names_match_the_glossary():
    """The front end's lane names (frames.js STATE_LANES) are the glossary's draft names, in the classifier's order."""
    src = (APP / "frontend/js/frames.js").read_text()
    lanes = re.findall(r"\['(\w+)', '([^']+)'\]", src[src.index("STATE_LANES"):src.index("];", src.index("STATE_LANES"))])
    assert lanes == [(s["id"], s["name"]) for s in GLOSSARY["states"]]


# job 3, phase 5 (OD-28): the judgement words the job 3 brief lists (FEEDBACK_RESEARCH.md section 5 is not in the repo, so
# the brief's list is used). Scanned over every user-facing string above plus every string of the comparison wording file.
# Two exceptions, both named here: the phrase "try again" in error messages (it tells the user to repeat a request, it is
# not advice about climbing), and the comparison's first 'always' sentence, which the brief gives word for word and which
# says that a difference does NOT show 'better'.
JUDGEMENT = ["better", "worse", "improve", "improves", "improved", "improvement", "improving", "should", "try", "good", "bad",
             "too fast", "too slow", "great", "poor"]
ALLOWED_PHRASES = [re.compile(r"\btry again\b", re.I),
                   # tips job (phase 6, OD-30): the section's own name, given in the brief, wherever the app names the section
                   re.compile(r"\bThings to try\b")]
# tips job (phase 6, OD-30): logged exceptions limited to the Things to try section, that is to strings of tips.json only:
# the experiment line "You could try ..." and the coach-tip line "A common tip ...". Anywhere else they are hits.
TIPS_ONLY_PHRASES = [re.compile(r"\bYou could try\b"), re.compile(r"\bA common tip\b")]


def _json_strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if not k.startswith("_"):
                yield from _json_strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _json_strings(v, f"{path}.{i}")


def test_no_judgement_words_in_user_text_or_comparison_wording():
    wording = json.loads((APP / "config/comparison_wording.json").read_text())
    allowed = set(wording.get("allowed_judgement_words_in", []))
    assert allowed == {"always.0"}, "only the brief's own sentence may carry a judgement word"
    exact = {s for p, s in _json_strings(wording) if p in allowed}       # the same sentence, copied into route.js, is allowed too
    strings = [(w, s) for w, s in _user_strings() if s not in exact] + [(f"comparison_wording {p}", s) for p, s in _json_strings(wording) if p not in allowed]
    pats = [(w, re.compile(rf"\b{re.escape(w)}\b", re.I)) for w in JUDGEMENT]
    hits = []
    for where, text in strings:
        t = text
        for a in ALLOWED_PHRASES + (TIPS_ONLY_PHRASES if where.startswith("tips.json ") else []):
            t = a.sub("", t)
        hits += [f"{where}: '{w}': {text!r}" for w, p in pats if p.search(t)]
    assert not hits, "\n".join(hits)


def test_tips_only_phrases_appear_only_in_the_tips_section():
    """'You could try' and 'A common tip' are allowed in tips.json and nowhere else (front end, back end, other configs)."""
    hits = [f"{w}: {t!r}" for w, t in _user_strings() if not w.startswith("tips.json ") for p in TIPS_ONLY_PHRASES if p.search(t)]
    assert not hits, "\n".join(hits)
    assert any(p.search(t) for w, t in _tips_strings() for p in TIPS_ONLY_PHRASES), "the scan reads tips.json"


def test_observation_and_comparison_wording_has_no_banned_topics():
    """Never depth, wall distance, grip, force, toes or hip rotation; LDLJ and SPARC are not named (job 3 brief, phase 5;
    tips job brief). Scans the observation, Things to try and comparison wording files."""
    wording = json.loads((APP / "config/comparison_wording.json").read_text())
    texts = [s for _, s in _obs_strings()] + [s for _, s in _tips_strings()] + [s for _, s in _json_strings(wording)] + [s for _, s in _warning_strings()]
    # tips job: also toes and hip rotation (the brief's wording rules for all new text)
    bad = re.compile(r"\b(depth|distance to the wall|wall distance|grip|force|toes?|hip rotation|LDLJ|SPARC|jerk|because|caused?)\b", re.I)
    hits = [t for t in texts if bad.search(t)]
    assert not hits, hits
