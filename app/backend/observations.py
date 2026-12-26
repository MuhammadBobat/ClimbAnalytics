"""Written observations, feedback tier 1 (job 3, phase 5; exploratory; OD-28). Template sentences only: no free text, no model.

Each sentence restates measures already shown in the measures table (never a new number), says over which time, names an
estimate as an estimate, and carries: text, measure ids, decision ids, time range, the status tag (Exploratory) and a time
the video can jump to. Wording rules (as listed in the job 3 brief, since FEEDBACK_RESEARCH.md is not in the repo; D-010,
D-015): no grading or judging, no cause, no advice; never depth, wall distance, grip or force; LDLJ and SPARC are not shown;
a measure that is not available gives no sentence, and a speed sentence says when the camera-motion check warned.
At most six sentences. The templates are in TEMPLATES below, so the wording lint can scan them.
"""
from __future__ import annotations

from pathlib import Path

from . import paths, rechain

MAX_SENTENCES = 6
STATE_PHRASE = {"immobility": "calmer moments", "postural_regulation": "moments with only the hips moving",
                "hold_interaction": "moments with only a hand or foot moving", "traction": "moments with the hips and a hand or foot moving"}
TEMPLATES = {
    "judged": "Over the whole clip (0 to {dur} s), the app could judge {judged} of the moments and could not judge {unk}.",
    "largest": "Of the judged moments in the whole clip, {pct} were {phrase}, the largest of the four shares.",
    "speed": "Over the whole clip, your typical hip speed was {med} torso lengths per second; this is an estimate from the body points.",
    "speed_camera": " The camera-motion check warned for this clip, so this speed may be off.",
    "fast": "Over the whole clip, one measured moment in ten had a hip speed above {p90} torso lengths per second.",
    "no_pause": "In the whole clip there were no pauses of 3 s or more.",
    "pauses": "In the whole clip there {verb} {n} {noun} of 3 s or more, {tot} s in total ({share} of the clip); the first began at {first} s.",
}


def _pct(x: float) -> str:
    """A share as a whole percent, as the PDF writes it: above 0 but under 0.5% is "less than 1%", and under 100% but above
    99.5% is "more than 99%", so a sentence never says 0% or 100% for a share that is not exactly that."""
    if 0 < x < 0.005:
        return "less than 1%"
    if 0.995 < x < 1:
        return "more than 99%"
    return f"{round(x * 100)}%"


def _n(v: float, nd: int = 2) -> str:
    """At most nd decimals, as the measures table shows them (3 for speeds)."""
    s = f"{v:.{nd}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def build(clip: dict, checks: list[dict], measures: list[dict], fr: dict | None) -> list[dict]:
    fps = clip["video"]["fps"]
    n = fr["n"] if fr else clip["video"].get("n_frames") or 0
    dur = round(n / fps, 1) if fps else None
    mv = {m["id"]: (m["value"] if m.get("status") != "not_available" else None) for m in measures}
    camera_warn = any(c.get("id") == "camera_motion" and c.get("result") == "warn" for c in checks)
    whole = [0.0, dur]
    out: list[dict] = []

    def add(key, text, ids, refs, jump=0.0):
        out.append({"id": key, "text": text, "measure_ids": ids, "decision_refs": refs, "time_range_s": whole,
                    "jump_to_s": round(float(jump), 2), "status": "exploratory"})

    unk = mv.get("state_share_unknown")
    if unk is not None and dur:
        add("judged", TEMPLATES["judged"].format(dur=_n(dur, 1), judged=_pct(1 - unk), unk=_pct(unk)), ["state_share_unknown"], ["D-035"])
    shares = {s: mv.get(f"state_share_{s}") for s in STATE_PHRASE}
    known = {s: v for s, v in shares.items() if v is not None}
    if known:
        top = max(known, key=known.get)
        first = next((t for t, s in enumerate(fr["state"]) if s == top), 0) if fr else 0
        add("largest", TEMPLATES["largest"].format(pct=_pct(known[top]), phrase=STATE_PHRASE[top]), [f"state_share_{top}"],
            ["D-003", "D-035"], first / fps)
    med = mv.get("pelvis_speed_median")
    if med is not None:
        add("speed", TEMPLATES["speed"].format(med=_n(med, 3)) + (TEMPLATES["speed_camera"] if camera_warn else ""),
            ["pelvis_speed_median"], ["D-036"] + (["D-052"] if camera_warn else []))
    p90 = mv.get("pelvis_speed_p90")
    if p90 is not None:
        first = 0
        if fr is not None:
            first = next((t for t in range(n) if fr["speed"][t] == fr["speed"][t] and fr["speed"][t] > p90), 0)
        add("fast", TEMPLATES["fast"].format(p90=_n(p90, 3)) + (TEMPLATES["speed_camera"] if camera_warn else ""),
            ["pelvis_speed_p90"], ["D-036"] + (["D-052"] if camera_warn else []), first / fps)
    cnt, tot, share = mv.get("plateau_count"), mv.get("plateau_total_s"), mv.get("plateau_share_of_clip")
    if cnt is not None and tot is not None and share is not None:
        if cnt == 0:
            add("pauses", TEMPLATES["no_pause"], ["plateau_count"], ["D-036", "D-060"])
        else:
            first = next((t for t in range(n) if fr["plateau"][t]), 0) if fr is not None else 0
            add("pauses", TEMPLATES["pauses"].format(verb="was" if cnt == 1 else "were", n=int(cnt), noun="pause" if cnt == 1 else "pauses",
                                                     tot=_n(tot, 1), share=_pct(share), first=_n(first / fps, 1)),
                ["plateau_count", "plateau_total_s", "plateau_share_of_clip"], ["D-036", "D-060"], first / fps)
    return out[:MAX_SENTENCES]


def for_clip(clip_dir: Path) -> list[dict]:
    clip = paths.load_json(clip_dir / "clip.json")
    checks = paths.load_json(clip_dir / "checks.json") if (clip_dir / "checks.json").exists() else []
    measures = paths.load_json(clip_dir / "measures.json")["measures"]
    fr = rechain.read_frames(clip_dir / "frames.csv") if (clip_dir / "frames.csv").exists() else None
    return build(clip, checks, measures, fr)
