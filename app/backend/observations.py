"""Written observations (job 3, OD-28; cut down in the tips job, phase 4, OD-31 and OD-32). Exploratory. Template text only.

The four generic sentences of job 3 (judged share, calmer-moments share, typical hip speed, fastest hip speed) are deleted:
they only restated numbers the measures table already shows. Two things are left:
1. the pause line: how many pauses of 3 s or more there were (D-036, D-060), then one numbered item per pause with its
   start and end time and its own Go-to time. The pauses come from backend/pauses.py, the same list as every other place.
   No pause, no line.
2. the "About this clip" line, shown only when something is wrong: an input warning fired, or a body part was filled
   across a gap or not estimated for a larger share of the clip than the "worth mentioning" cut (app/config/
   observations.json, set from the five own clips, provisional, OD-32). It names what and how long; nothing else.
Every string is in app/config/observations.json, so the wording lint can scan it.

Tips follow-up (items 2 and 4; OD-39, OD-41): BOTH are switched off. The pause line is hidden while the pause measure is
being checked (the author labelled 3 of the 4 pauses on IMG_2416 as not real), and the About line is replaced by the
body-point warnings at the top of the review and the PDF (clip_extras.body_point_warnings). build() returns no sentence and
no About line, with the reason; pause_sentence and about_line stay for when the pause measure returns.
"""
from __future__ import annotations

from pathlib import Path

from . import paths

CONFIG = paths.CONFIG_DIR / "observations.json"


def _n(v: float, nd: int = 1) -> str:
    """Seconds with one decimal, always (3.0 s, not 3 s), so a list of times reads evenly."""
    return f"{float(v):.{nd}f}"


def not_seen_shares(rel: dict) -> dict:
    """Per body part, the share of the clip's frames in which it was filled across a gap or not estimated."""
    n = rel["n_frames"] or 1
    return {g["id"]: (g["frames"]["filled"] + g["frames"]["not_estimated"]) / n for g in rel["groups"]}


def pause_sentence(pl: dict, W: dict) -> dict | None:
    if pl.get("status") != "ok" or not pl.get("count"):
        return None
    ps = pl["pauses"]
    lead = W["pauses_lead_one"] if len(ps) == 1 else W["pauses_lead_many"].format(n=len(ps))
    items = [{"n": p["n"], "text": W["pause_item"].format(k=p["n"], start=_n(p["start_s"]), end=_n(p["end_s"]), dur=_n(p["duration_s"])),
              "time_range_s": [p["start_s"], p["end_s"]], "jump_to_s": round(p["start_s"], 2)} for p in ps]
    return {"id": "pauses", "text": lead, "items": items, "count": len(ps), "measure_ids": ["plateau_count", "plateau_total_s"],
            "decision_refs": pl["decision_refs"], "time_range_s": [ps[0]["start_s"], ps[-1]["end_s"]],
            "jump_to_s": round(ps[0]["start_s"], 2), "status": "exploratory"}


def about_line(rel: dict, checks: list[dict], W: dict) -> dict | None:
    """The 'About this clip' line, or None when nothing is wrong."""
    cut = (W.get("worth_mentioning") or {}).get("cut")
    shares = not_seen_shares(rel)
    groups = {g["id"]: g for g in rel["groups"]}
    parts = [gid for gid, s in shares.items() if cut is not None and s > cut]
    warns = [c for c in checks if c.get("result") == "warn"]
    if not parts and not warns:
        return None
    bits = []
    for g in parts:
        fr_, no_ = groups[g]["frames"]["filled"], groups[g]["frames"]["not_estimated"]
        key = "about_part_both" if fr_ and no_ else "about_part_filled" if fr_ else "about_part_none"
        bits.append(W[key].format(part=W["part_names"].get(g, g), filled=_n(groups[g]["seconds"]["filled"]),
                                  none=_n(groups[g]["seconds"]["not_estimated"])))
    if warns:
        labels = ", ".join(c.get("label", c.get("id")) for c in warns)
        bits.append((W["about_warnings_one"] if len(warns) == 1 else W["about_warnings_many"]).format(labels=labels))
    end = "" if not parts else " " + (W["about_end"] if len(parts) == 1 else W["about_end_many"])
    text = f"{W['about_lead']} {'; '.join(bits)}.{end}"
    return {"id": "about_clip", "title": W["about_title"], "text": text, "parts": parts, "warnings": [c["id"] for c in warns],
            "cut": cut, "decision_refs": ["D-030", "D-035"], "status": "exploratory"}


SUSPENDED = {"pauses": "hidden until the pause measure is evaluated (OD-41)",
             "about_clip": "replaced by body-point warnings at the top of the review and the PDF (OD-39)"}


def build(clip_dir: Path) -> dict:
    """{"sentences": [], "about": None, "suspended": {...}}: both observations are switched off (tips follow-up, OD-39, OD-41)."""
    return {"sentences": [], "about": None, "suspended": dict(SUSPENDED)}


def for_clip(clip_dir: Path) -> list[dict]:
    """The sentences only (kept for older callers)."""
    return build(Path(clip_dir))["sentences"]
