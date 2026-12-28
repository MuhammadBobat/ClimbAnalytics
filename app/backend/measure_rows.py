"""How measures are laid out in the PDF (second overnight run, phase 1); the same rules as app/frontend/js/measures.js.

In the catalogue's groups, each with one shared explanation; a measure marked "shown_with" sits in the row of the measure
it equals (Average hip speed and Hip distance per second are almost exactly the same number); a listed measure whose value is exactly 0
gets the catalogue's zero note. Formatting only: nothing here computes a measure.
"""
from __future__ import annotations


def fmt_value(v) -> str:
    if v is None:
        return "Not available"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{v:,.0f}"
    return str(v)


def label(m: dict, cat: dict) -> str:
    return (cat.get(m["id"]) or {}).get("label") or m.get("label") or m["id"]


WINDOW_UNIT = ("the whole clip", "the time between your corrected start and end")   # ui-tidy-1228 (D-098)


def unit(m: dict, cat: dict) -> str:
    """The plain unit; on the corrected-window basis a share of the whole clip is a share of that window (D-098)."""
    u = (cat.get(m["id"]) or {}).get("unit") or m.get("unit") or ""
    return u.replace(*WINDOW_UNIT) if m.get("basis") == "corrected_window" else u


def grouped(measures: list[dict], catalogue: dict) -> list[dict]:
    """[{"group": {id, title, explanation} | None, "rows": [{"m": m, "also": [m2, ...]}]}] in catalogue order."""
    cat = {m["id"]: m for m in catalogue.get("measures", [])}
    by_id = {m["id"]: m for m in measures}
    partner = {m["id"]: cat[m["id"]]["shown_with"] for m in measures
               if cat.get(m["id"], {}).get("shown_with") in by_id}
    row = lambda m: {"m": m, "also": [x for x in measures if partner.get(x["id"]) == m["id"]]}   # noqa: E731
    used, out = set(), []
    for g in catalogue.get("groups", []):
        if g.get("hidden"):            # tips follow-up, item 4 (OD-41): the pause group is not shown while it is being checked
            used.update(g["measures"])
            continue
        rows = [row(by_id[i]) for i in g["measures"] if i in by_id and i not in partner]
        for r in rows:
            used.add(r["m"]["id"]); used.update(x["id"] for x in r["also"])
        if rows:
            out.append({"group": g, "rows": rows})
    rest = [row(m) for m in measures if m["id"] not in used and m["id"] not in partner]
    if rest:
        out.append({"group": None, "rows": rest})
    return out


def hidden_ids(catalogue: dict) -> set[str]:
    """Measures in a group marked hidden (OD-41): kept in measures.json and the exports, not shown."""
    return {i for g in catalogue.get("groups", []) if g.get("hidden") for i in g["measures"]}


def zero_note(m: dict, catalogue: dict) -> str | None:
    if m.get("value") != 0 or isinstance(m.get("value"), bool):
        return None
    return catalogue.get("zero_note") if m["id"] in catalogue.get("zero_note_measures", []) else None


def also_lines(r: dict, catalogue: dict) -> list[str]:
    """For a merged row: 'Same number as ...' when the partner shows the same value, else the partner's own value."""
    cat = {m["id"]: m for m in catalogue.get("measures", [])}
    own = fmt_value(r["m"].get("value"))
    out = []
    for x in r["also"]:
        v = fmt_value(x.get("value"))
        out.append(f"{label(x, cat)}: the same at this precision." if v == own else f"{label(x, cat)}: {v} {unit(x, cat)}".rstrip())
    return out
