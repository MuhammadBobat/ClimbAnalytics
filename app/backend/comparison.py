"""Whole-attempt comparison of two clips on one route (job 3, phase 6; exploratory; OD-29).

Works without hold alignment, so it uses only time-based and torso-scaled measures (time shares, hip speeds, pauses), each
attempt's headline numbers against the other's: the whole clip, or the climber's corrected start and end where one is saved
(ui-tidy-1228, D-098, backend/headline.py); a warning says so when the two attempts are on different bases. A measure whose band is 0 (the pause count) gets its two values and the raw difference only
("raw", tips job, OD-36). A difference no larger than the measure's "similar" band in app/config/noise_floor.json
(pose noise only, phase 3) is "similar"; otherwise "higher" or "lower". Never better or worse, never a cause. Every word is
in app/config/comparison_wording.json. Warns when the camera-motion check or the picture size differs between the two, and
(job 9, D-101) when the frame rate or the picture size differs, because speed measures change with both (D-069).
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
    (robustness check, D-069), so a difference gets the warn_recording warning. `clips` are clip.json dicts."""
    W = paths.load_json(WORDING)
    rows = []
    for i, c in enumerate(clips):
        v = c.get("video") or {}
        rows.append({"id": c.get("id"), "name": (names[i] if names else c.get("original_filename")),
                     "fps": v.get("fps"), "width": v.get("width"), "height": v.get("height")})
    fps = [r["fps"] for r in rows if isinstance(r["fps"], (int, float)) and r["fps"] > 0]
    sizes = {(r["width"], r["height"]) for r in rows if r["width"] and r["height"]}
    fps_d = any(_fps_differ(a, b) for i, a in enumerate(fps) for b in fps[i + 1:])
    size_d = len(sizes) > 1
    warning = None
    if fps_d or size_d:
        what = W["warn_recording_what"]["both" if fps_d and size_d else "fps" if fps_d else "size"]
        details = "; ".join(W["recording_item"].format(name=r["name"], fps=_fmt(round(float(r["fps"]), 2)) if r["fps"] else "unknown",
                                                       w=r["width"], h=r["height"]) for r in rows)
        warning = W["warn_recording"].format(what=what, details=details)
    return {"frame_rate_differs": fps_d, "picture_size_differs": size_d, "differs": fps_d or size_d,
            "clips": [{k: r[k] for k in ("id", "fps", "width", "height")} for r in rows],
            "fps_tolerance_share": FPS_REL_TOL, "warning": warning, "decision_refs": ["D-069", "D-101"]}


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
    warnings = []
    ca, cb = A["checks"].get("camera_motion", {}).get("result"), B["checks"].get("camera_motion", {}).get("result")
    if ca != cb:
        warnings.append(W["warn_camera"].format(a=a, b=b, ra=W["check_result"].get(ca, "not checked"), rb=W["check_result"].get(cb, "not checked")))
    elif ca == "warn":
        warnings.append(W["warn_camera_moved"].format(which="both attempts"))
    sa = (A["clip"]["video"]["width"], A["clip"]["video"]["height"])
    sb = (B["clip"]["video"]["width"], B["clip"]["video"]["height"])
    if sa != sb:
        warnings.append(W["warn_size"].format(a=a, b=b, sa=f"{sa[0]} x {sa[1]} pixels", sb=f"{sb[0]} x {sb[1]} pixels"))
    rec = recording([A["clip"], B["clip"]], [a, b])          # job 9 (D-101): frame rate or picture size differ
    if rec["warning"]:
        warnings.append(rec["warning"])
    ba, bb = A["basis"], B["basis"]
    if ba["corrected_by_you"] != bb["corrected_by_you"]:      # D-098 item 6: one corrected window, one whole clip
        cor, whole = (a, b) if ba["corrected_by_you"] else (b, a)
        warnings.append(W["warn_basis"].format(corrected=cor, whole=whole, window=(ba if ba["corrected_by_you"] else bb)["window"]["text"]))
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
            "always": W["always"], "intro": W["intro"].format(a=a, b=b), "warnings": warnings, "sentences": sentences,
            "noise_floor": None if noise is None else {"covers": noise["covers"], "not_covered": noise["not_covered"], "sigma_torso": noise["sigma_torso"]},
            "decision_refs": ["D-008", "D-020", "D-052", "D-054"]}
