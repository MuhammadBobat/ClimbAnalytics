"""Whole-attempt comparison of two clips on one route (job 3, phase 6; exploratory; OD-29).

Works without hold alignment, so it uses only time-based and torso-scaled measures (time shares, hip speeds, pauses), each
attempt's headline numbers against the other's: the whole clip, or the climber's corrected start and end where one is saved
(ui-tidy-1228, D-098, backend/headline.py); a warning says so when the two attempts are on different bases. A measure whose band is 0 (the pause count) gets its two values and the raw difference only
("raw", tips job, OD-36). A difference no larger than the measure's "similar" band in app/config/noise_floor.json
(pose noise only, phase 3) is "similar"; otherwise "higher" or "lower". Never better or worse, never a cause. Every word is
in app/config/comparison_wording.json. Warns when the camera-motion check or the picture size differs between the two, and
(job 9, D-101) when the frame rate or the picture size differs, because speed measures change with both (D-069). Since 0.11.0
(D-102) all of these are lines of ONE "Compare with care" warning (`caution`), never separate warnings.
Per-move comparison (alignment by hold sequence, D-020) is a stretch goal and is not built.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import headline, measure_rows, paths

WORDING = paths.CONFIG_DIR / "comparison_wording.json"
NOISE = paths.CONFIG_DIR / "noise_floor.json"


def _fmt(v) -> str:
    """As the measures table shows a value: at most 3 decimals, no trailing zeros."""
    if isinstance(v, int) and not isinstance(v, bool):
        return str(v)
    s = f"{float(v):.3f}".rstrip("0").rstrip(".")
    return s if s != "-0" else "0"


def _date(iso: str | None) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").strftime("%d %b %Y, %H:%M UTC")
    except (TypeError, ValueError):
        return "date not known"


# Job 9 (DECISIONS.md D-101): two frame rates count as different when they differ by more than this share of the higher one,
# so 29.97 and 30 (one phone setting, read two ways) are the same and 24 and 25 are not. No literature source: engineering
# heuristic, not tested on footage.
FPS_REL_TOL = 0.02


def _fps_differ(a: float, b: float) -> bool:
    return abs(a - b) > FPS_REL_TOL * max(a, b)


def recording(clips: list[dict], names: list[str] | None = None) -> dict:
    """Frame rate and upright picture size of each attempt and whether they differ (D-101). Speed measures change with both
    (robustness check, D-069). `clips` are clip.json dicts. Since 0.11.0 (D-102) the sentences are lines of the one caution
    (caution()), not a warning of their own."""
    rows = []
    for i, c in enumerate(clips):
        v = c.get("video") or {}
        rows.append({"id": c.get("id"), "name": (names[i] if names else c.get("original_filename")),
                     "fps": v.get("fps"), "width": v.get("width"), "height": v.get("height")})
    fps = [r["fps"] for r in rows if isinstance(r["fps"], (int, float)) and r["fps"] > 0]
    sizes = {(r["width"], r["height"]) for r in rows if r["width"] and r["height"]}
    fps_d = any(_fps_differ(a, b) for i, a in enumerate(fps) for b in fps[i + 1:])
    size_d = len(sizes) > 1
    return {"frame_rate_differs": fps_d, "picture_size_differs": size_d, "differs": fps_d or size_d,
            "clips": [{k: r[k] for k in ("id", "fps", "width", "height")} for r in rows], "_rows": rows,
            "fps_tolerance_share": FPS_REL_TOL, "decision_refs": ["D-069", "D-101"]}


def recording_public(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def recording_lines(rec: dict, W: dict) -> list[dict]:
    """The picture-size and frame-rate lines of the caution, and the robustness-check line once after them (D-069, D-101)."""
    rows, lines = rec["_rows"], []
    if rec["picture_size_differs"]:
        lines.append({"id": "picture_size", "text": W["cause_picture_size"].format(
            details="; ".join(W["size_item"].format(name=r["name"], w=r["width"], h=r["height"]) for r in rows))})
    if rec["frame_rate_differs"]:
        lines.append({"id": "frame_rate", "text": W["cause_frame_rate"].format(
            details="; ".join(W["fps_item"].format(name=r["name"], fps=_fmt(round(float(r["fps"]), 2)) if r["fps"] else "unknown") for r in rows))})
    if lines:
        lines.append({"id": "speed_check", "text": W["speed_check"]})
    return lines


def caution(lines: list[dict], W: dict) -> dict | None:
    """One 'Compare with care' warning per comparison (finish-1228-merge, DECISIONS.md D-102, contract 0.11.0): every cause is
    a line of it, ending with the Route page's standing sentence (caution_end). None when nothing differs."""
    if not lines:
        return None
    lines = lines + [{"id": "end", "text": W["caution_end"]}]
    return {"title": W["caution_title"], "causes": [x["id"] for x in lines if x["id"] not in ("speed_check", "end")],
            "lines": lines, "text": " ".join(x["text"] for x in lines), "decision_refs": ["D-098", "D-101", "D-102"]}


def route_caution(clips: list[dict]) -> tuple[dict, dict | None]:
    """For the Route page table (every attempt asked): the recording facts and the caution (frame rate, picture size)."""
    W = paths.load_json(WORDING)
    rec = recording(clips)
    return recording_public(rec), caution(recording_lines(rec, W), W)


def _load(clip_dir: Path) -> dict:
    clip = paths.load_json(clip_dir / "clip.json")
    checks = paths.load_json(clip_dir / "checks.json") if (clip_dir / "checks.json").exists() else []
    measures = paths.load_json(clip_dir / "measures.json")["measures"]
    hl = headline.for_clip(clip_dir, clip, measures)       # ui-tidy-1228 (D-098): each attempt's headline basis
    return {"clip": clip, "checks": {c["id"]: c for c in checks}, "basis": headline.summary(hl),
            "values": {m["id"]: (m["value"] if m.get("status") != "not_available" else None) for m in hl["measures"]}}


def build(dir_a: Path, dir_b: Path) -> dict:
    W = paths.load_json(WORDING)
    noise = paths.load_json(NOISE) if NOISE.exists() else None
    cat = paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")
    A, B = _load(dir_a), _load(dir_b)
    name = lambda x: W["attempt_name"].format(name=x["clip"]["original_filename"], date=_date(x["clip"].get("created_at")))  # noqa: E731
    a, b = name(A), name(B)
    lines = []                                                # D-102: every cause is one line of one caution
    ca, cb = A["checks"].get("camera_motion", {}).get("result"), B["checks"].get("camera_motion", {}).get("result")
    if ca != cb:
        lines.append({"id": "camera_motion", "text": W["cause_camera_motion"].format(a=a, b=b, ra=W["check_result"].get(ca, "not checked"), rb=W["check_result"].get(cb, "not checked"))})
    elif ca == "warn":
        lines.append({"id": "camera_moved", "text": W["cause_camera_moved"].format(which="both attempts")})
    lines += recording_lines(recording([A["clip"], B["clip"]], [a, b]), W)     # picture size (camera position, hip speed) and frame rate
    ba, bb = A["basis"], B["basis"]
    if ba["corrected_by_you"] != bb["corrected_by_you"]:      # D-098 item 6: one corrected window, one whole clip
        cor, whole = (a, b) if ba["corrected_by_you"] else (b, a)
        lines.append({"id": "basis", "text": W["cause_basis"].format(corrected=cor, whole=whole, window=(ba if ba["corrected_by_you"] else bb)["window"]["text"])})
    sentences = []
    hidden = measure_rows.hidden_ids(cat)
    for m in cat["measures"]:
        if m.get("shown_with"):
            continue                                   # shown in the row of the measure it equals (0.3.0)
        if m["id"] in hidden:
            continue                                   # tips follow-up, item 4 (OD-41): the pause measures are being checked
        mid, label = m["id"], m["label"]
        va, vb = A["values"].get(mid), B["values"].get(mid)
        unit = f" {m['unit']}" if m.get("unit") and m["unit"] != "count" else ""   # "4 against 3", not "4 count against 3 count"
        if va is None or vb is None:
            sentences.append({"measure_id": mid, "verdict": "missing", "text": W["missing"].format(label=label)})
            continue
        band = ((noise or {}).get("measures", {}).get(mid) or {}).get("similar_band")
        fa, fb = _fmt(va) + unit, _fmt(vb) + unit
        if band is None:
            verdict, text = "no_floor", W["no_floor"].format(label=label, a=a, b=b, va=fa, vb=fb)
        elif band <= 0:                                 # tips job, phase 3 (OD-36): a band of 0 is not usable (pause count)
            verdict, text = "raw", W["raw"].format(label=label, a=a, b=b, va=fa, vb=fb, d=_fmt(round(abs(float(vb) - float(va)), 6)))
        elif abs(float(vb) - float(va)) <= band:
            verdict, text = "similar", W["similar"].format(label=label, a=a, b=b, va=fa, vb=fb)
        else:
            verdict = "higher" if vb > va else "lower"
            text = W[verdict].format(label=label, a=a, b=b, va=fa, vb=fb)
        sentences.append({"measure_id": mid, "verdict": verdict, "text": text, "band": band, "difference": round(float(vb) - float(va), 6)})
    return {"exploratory": True, "a": {"id": A["clip"]["id"], "name": a, "basis": ba["basis"]}, "b": {"id": B["clip"]["id"], "name": b, "basis": bb["basis"]},
            "always": W["always"], "intro": W["intro"].format(a=a, b=b), "caution": caution(lines, W), "sentences": sentences,
            "noise_floor": None if noise is None else {"covers": noise["covers"], "not_covered": noise["not_covered"], "sigma_torso": noise["sigma_torso"]},
            "decision_refs": ["D-008", "D-020", "D-052", "D-054"]}
