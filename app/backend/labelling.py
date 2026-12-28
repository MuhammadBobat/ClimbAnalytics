"""Hidden labelling page, back end (labelling job 6; CONTRACT.md 0.7.0, section 12). EXPLORATORY. DECISIONS.md D-095.

The author labels their own clips: climb start and end, hand and foot contacts (limb, hold from a hold layout drawn on a
reference frame, start and end), and real pauses. Labels go to evaluation/labels/own_clips_v0.json (CLIMB_LABELS_FILE
overrides the path, for tests), in the v0 format with one new list per clip, `labellings`, so a clip can be labelled again
later and both versions are kept. The v0 fields already in the file are never changed.

Rules the server enforces (D-095):
- The system's guess is hidden during the first pass. It is shown only through POST .../reveal, which first records
  `guess_seen_at` in the labels file; a GET of the guess before that is refused.
- After the guess was seen, every change needs a reason and is written to the labelling's `revisions` with the date, the
  reason, `post_hoc: true`, and the field's old and new value.
- Only the latest labelling of a clip can be changed. A new labelling records whether the guess was seen in an earlier one.
- Hold ids are tied to one layout (its fingerprint is stored with the labelling); a changed layout is refused, never mixed.
Nothing here is shown in the review, and nothing here changes a measure, a status or a threshold.
The climber's corrections (corrections.json, job 7) are never read here: the guess is built from the system's own files
only (contacts.csv, route.json's found holds, frames.csv), and a corrections file is refused as a labels file (D-090).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import os
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path

from . import clip_extras, holds_route, paths, pauses, version

LIMBS = ("left_hand", "right_hand", "left_foot", "right_foot")
POINT_OF = {"left_hand": "left_wrist", "right_hand": "right_wrist", "left_foot": "left_ankle", "right_foot": "right_ankle"}
LIMB_OF = {v: k for k, v in POINT_OF.items()}
SUBDIR = "labelling"                 # in a clip folder: the labelling layout (holds.json, reference.jpg), never the stage's files
_LOCK = threading.Lock()
NO_HOLDS = ("The hold layer did not run for this clip (its five settings are unset), so the app has no contacts, moves or "
            "hold-based start, end or pauses for it.")


class LabelError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def labels_path() -> Path:
    return Path(os.environ.get("CLIMB_LABELS_FILE", paths.REPO / "evaluation" / "labels" / "own_clips_v0.json"))


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _scorer():
    """validation/score_own_labels.py, loaded by path (the one source of the counting rules)."""
    spec = importlib.util.spec_from_file_location("score_own_labels", paths.REPO / "validation" / "score_own_labels.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------------ labels file

def load_doc() -> dict:
    p = labels_path()
    if not p.exists():
        return {"version": "v0", "labelled_by": "author", "clips": []}
    doc = json.loads(p.read_text())
    if doc.get("kind") == "climber_correction" or doc.get("not_a_label") is True:    # job 7: corrections are never labels (D-090)
        raise LabelError(409, "not_labels", "This file holds a climber's corrections, not labels. Corrections are never used as labels.")
    return doc


def _save_doc(doc: dict) -> None:
    p = labels_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def _entry(doc: dict, name: str, create: bool) -> dict | None:
    e = next((c for c in doc.setdefault("clips", []) if c.get("clip") == name), None)
    if e is None and create:
        e = {"clip": name, "start_s": None, "end_s": None, "pauses": []}
        doc["clips"].append(e)
    return e


def _summary(l: dict) -> dict:
    return {"id": l["id"], "started_at": l.get("started_at"), "updated_at": l.get("updated_at"),
            "guess_seen_at": l.get("guess_seen_at"), "prior_guess_seen": l.get("prior_guess_seen", False),
            "n_contacts": len(l.get("contacts") or []), "n_pauses": len(l.get("pauses") or []),
            "n_revisions": len(l.get("revisions") or [])}


def clip_labels(clip: dict) -> dict:
    """What the page needs: the latest labelling in full and the others as summaries only, so a new pass stays blind to
    the earlier ones."""
    e = _entry(load_doc(), clip["original_filename"], False) or {}
    labs = e.get("labellings") or []
    return {"clip": clip["original_filename"], "app_clip_id": clip["id"], "labels_file": str(labels_path()),
            "labellings": [_summary(l) for l in labs], "current": labs[-1] if labs else None,
            "v0": {k: e.get(k) for k in ("start_s", "end_s") if k in e} or None}


def start_labelling(clip: dict) -> dict:
    with _LOCK:
        doc = load_doc()
        e = _entry(doc, clip["original_filename"], True)
        labs = e.setdefault("labellings", [])
        lab = {"id": f"L{len(labs) + 1}", "app_clip_id": clip["id"], "fps": clip["video"]["fps"],
               "n_frames": clip["video"]["n_frames"], "duration_s": clip["video"]["duration_s"],
               "started_at": _now(), "updated_at": _now(), "guess_seen_at": None,
               "prior_guess_seen": any(l.get("guess_seen_at") for l in labs),
               "layout": None, "start_s": None, "end_s": None, "contacts": [], "pauses": [], "revisions": []}
        labs.append(lab)
        _save_doc(doc)
    return lab


def _latest(doc: dict, clip: dict, lid: str) -> dict:
    e = _entry(doc, clip["original_filename"], False)
    labs = (e or {}).get("labellings") or []
    if not labs or not any(l["id"] == lid for l in labs):
        raise LabelError(404, "not_found", "There is no labelling with this id for this clip.")
    if labs[-1]["id"] != lid:
        raise LabelError(409, "not_latest", "Only the latest labelling of a clip can be changed. Earlier ones are kept as they are.")
    return labs[-1]


def _num(v, what: str, dur: float):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > dur + 0.5:
        raise LabelError(400, "bad_request", f"{what} must be a time in seconds inside the clip, or empty.")
    return round(float(v), 3)


def _interval(x: dict, what: str, dur: float) -> tuple[float, float]:
    a, b = _num(x.get("start_s"), f"{what} start", dur), _num(x.get("end_s"), f"{what} end", dur)
    if a is None or b is None or b <= a:
        raise LabelError(400, "bad_request", f"Each {what} needs a start and an end, and the end must come after the start.")
    return a, b


def _clean(body: dict, lab: dict, layout: dict | None) -> dict:
    dur = float(lab.get("duration_s") or 1e9)
    out = {"start_s": _num(body.get("start_s"), "The climb start", dur), "end_s": _num(body.get("end_s"), "The climb end", dur)}
    if out["start_s"] is not None and out["end_s"] is not None and out["end_s"] <= out["start_s"]:
        raise LabelError(400, "bad_request", "The climb end must come after the climb start.")
    holds = {h["id"]: h for h in (layout or {}).get("holds", [])}
    contacts = []
    for c in body.get("contacts") or []:
        if c.get("limb") not in LIMBS:
            raise LabelError(400, "bad_request", "Each contact needs a limb: left hand, right hand, left foot or right foot.")
        hid = c.get("hold_id")
        if not isinstance(hid, int) or isinstance(hid, bool) or hid not in holds:
            raise LabelError(400, "bad_request", "Each contact needs a hold picked from the holds on the reference frame.")
        if holds[hid].get("class") == "descent_hold":
            raise LabelError(400, "bad_request", "A descent hold is not used for contacts.")
        a, b = _interval(c, "contact", dur)
        contacts.append({"limb": c["limb"], "hold_id": hid, "hold_class": holds[hid].get("class"),
                         "hold_centroid": [round(float(v), 1) for v in holds[hid]["centroid"]], "start_s": a, "end_s": b})
    out["contacts"] = sorted(contacts, key=lambda c: (c["start_s"], LIMBS.index(c["limb"])))
    out["pauses"] = sorted(({"start_s": a, "end_s": b} for a, b in (_interval(p, "pause", dur) for p in body.get("pauses") or [])),
                           key=lambda p: p["start_s"])
    return out


def save_labelling(clip: dict, clip_dir: Path, lid: str, body: dict) -> dict:
    """Replace the labelling's content. Before the guess was seen: no record. After: a reason is required and each changed
    field goes into `revisions` with post_hoc true."""
    with _LOCK:
        doc = load_doc()
        lab = _latest(doc, clip, lid)
        layout = None
        if body.get("contacts"):
            layout = layout_for(clip_dir, (lab.get("layout") or {}).get("source"))
            if layout is None:
                raise LabelError(409, "no_layout", "This clip has no hold layout yet. Find the holds first.")
            if lab.get("layout") and lab["layout"]["fingerprint"] != layout["fingerprint"]:
                raise LabelError(409, "layout_changed", "The hold layout of this clip changed since this labelling began, so its "
                                                        "hold numbers would no longer match. Start a new labelling.")
        new = _clean(body, lab, layout)
        changed = {k: (lab.get(k), v) for k, v in new.items() if lab.get(k) != v}
        if lab.get("guess_seen_at") and changed:
            reason = (body.get("reason") or "").strip()
            if not reason:
                raise LabelError(400, "reason_required", "You have seen the system's guess, so each change needs a reason. Write "
                                                         "why you changed it.")
            for k, (before, after) in changed.items():
                lab.setdefault("revisions", []).append({"date": _now(), "reason": reason, "post_hoc": True, "field": k,
                                                        "before": before, "after": after})
        lab.update(new)
        if layout is not None and not lab.get("layout"):
            lab["layout"] = {"source": layout["source"], "fingerprint": layout["fingerprint"]}
        if changed:
            lab["updated_at"] = _now()
            _save_doc(doc)
    return lab


def reveal(clip: dict, lid: str) -> dict:
    """Record that the guess is being shown (once), then the caller returns it."""
    with _LOCK:
        doc = load_doc()
        lab = _latest(doc, clip, lid)
        if not lab.get("guess_seen_at"):
            lab["guess_seen_at"] = _now()
            _save_doc(doc)
    return lab


def seen_labelling(clip: dict, lid: str) -> dict:
    e = _entry(load_doc(), clip["original_filename"], False)
    lab = next((l for l in (e or {}).get("labellings") or [] if l["id"] == lid), None)
    if lab is None:
        raise LabelError(404, "not_found", "There is no labelling with this id for this clip.")
    if not lab.get("guess_seen_at"):
        raise LabelError(409, "guess_hidden", "The system's guess stays hidden until you finish your first pass and choose to show it.")
    return lab


# ------------------------------------------------------------------------------------------------ hold layout

def fingerprint(holds: list[dict]) -> str:
    key = json.dumps([[h["id"], h.get("class"), h.get("polygon")] for h in holds], sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def layout_for(clip_dir: Path, source: str | None = None) -> dict | None:
    """The hold layout used for labelling: the hold layer's own holds.json when the stage ran, else the labelling layout
    made on request. `source` pins one of the two."""
    clip_dir = Path(clip_dir)
    cands = [("hold_layer", clip_dir / "holds.json", clip_dir / "reference.jpg"),
             ("labelling", clip_dir / SUBDIR / "holds.json", clip_dir / SUBDIR / "reference.jpg")]
    for src, hp, rp in cands:
        if (source is None or source == src) and hp.exists():
            d = paths.load_json(hp)
            holds = d.get("holds", [])
            return {"status": "ok", "source": src, "fingerprint": fingerprint(holds), "frame_index": d.get("frame_index"),
                    "layout_source": d.get("layout_source"), "holds": holds, "reference": rp if rp.exists() else None}
    return None


def _boxes_from_frames(frames_csv: Path, n: int):
    import numpy as np
    boxes = np.full((n, 4), np.nan)
    with open(frames_csv, newline="") as f:
        for r in csv.DictReader(f):
            t = int(r["frame_idx"])
            if t < n and r.get("box_x1") not in (None, ""):
                x1, y1, x2, y2 = (float(r[k]) for k in ("box_x1", "box_y1", "box_x2", "box_y2"))
                boxes[t] = [x1, y1, x2 - x1, y2 - y1]
    return boxes


run_layout = holds_route.layout          # seam: tests replace it (the real one runs arm B, D-049, under the pipeline python)


def make_layout(clip: dict, clip_dir: Path) -> dict:
    """Find the holds once for labelling (the hold layer's layout step, unedited, D-046), into labelling/. Never
    overwritten: hold ids must stay the same for every labelling of the clip."""
    clip_dir = Path(clip_dir)
    if clip.get("state") != "done":
        raise LabelError(409, "not_ready", "The clip is not done yet. Wait until processing has finished.")
    if layout_for(clip_dir) is not None:
        raise LabelError(409, "exists", "This clip already has a hold layout. It is kept so the hold numbers stay the same.")
    video = next(iter(sorted(clip_dir.glob("original.*"))), None)
    if video is None or not (clip_dir / "frames.csv").exists():
        raise LabelError(409, "file_missing", "This clip's original video or frames file is missing, so the holds cannot be found.")
    first_free = None
    if (clip_dir / "checks.json").exists():
        row = next((c for c in paths.load_json(clip_dir / "checks.json") if c.get("id") == "empty_wall_start"), None)
        if row and row.get("result") == "ok" and row.get("value") is not None:
            first_free = int(round(float(row["value"]) * clip["video"]["fps"]))
    out = clip_dir / SUBDIR
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    try:
        data = run_layout(video, _boxes_from_frames(clip_dir / "frames.csv", clip["video"]["n_frames"]), first_free, work)
        if "error" in data:
            raise LabelError(500, "layout_failed", f"The holds could not be found: {data['error']}")
        paths.write_json_atomic(out / "holds.json", {
            "schema_version": "0.2", "exploratory": True, "purpose": "labelling", "layout_source": data.get("layout_source"),
            "frame_index": data.get("frame_index"), "coordinate_space": "upright_pixels",
            "holds": [{"id": h["id"], "class": h["cls"], "polygon": h["polygon"], "centroid": h["centroid"], "conf": h["conf"]}
                      for h in data["holds"]]})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return layout_for(clip_dir, "labelling")


def layout_view(lay: dict | None) -> dict:
    if lay is None:
        return {"status": "not_available"}
    return {k: v for k, v in lay.items() if k != "reference"} | {"has_reference": lay.get("reference") is not None}


# ------------------------------------------------------------------------------------------------ the system's guess

def _unknown_runs(frames_csv: Path) -> dict:
    """Per limb, runs of frames where its point has no position (tier 3 or unavailable): never bridged (D-073)."""
    runs = {l: [] for l in LIMBS}
    with open(frames_csv, newline="") as f:
        rows = list(csv.DictReader(f))
    for limb, pt in POINT_OF.items():
        a = None
        for i, r in enumerate(rows):
            gap = r.get(f"{pt}_x") in (None, "")
            if gap and a is None:
                a = i
            if not gap and a is not None:
                runs[limb].append([a, i - 1])
                a = None
        if a is not None:
            runs[limb].append([a, len(rows) - 1])
    return runs


def system_guess(clip: dict, clip_dir: Path) -> dict:
    """The app's output for one clip, in the shape the scorer reads (schema climbanalytics.system_output.v1). Exploratory;
    display_allowed is False everywhere except this hidden page."""
    clip_dir = Path(clip_dir)
    fps, n = clip["video"]["fps"], clip["video"]["n_frames"]
    g = {"schema": "climbanalytics.system_output.v1", "clip": clip["original_filename"], "app_clip_id": clip["id"],
         "fps": fps, "n_frames": n, "duration_s": clip["video"].get("duration_s"), "made_at": _now(),
         "app_version": version.APP_VERSION, "git_commit": version.git_commit(), "exploratory": True, "display_allowed": False,
         "decision_refs": ["D-058", "D-072", "D-073", "D-088", "D-089", "D-095"]}
    # pose-only draft climb window (OD-25, D-058 rule shape): a hidden draft in the review (D-088)
    cw = None
    if clip_extras.CW_CONFIG.exists() and (clip_dir / "frames.csv").exists():
        try:
            cw = clip_extras.climb_window_view(clip_dir)
        except Exception as e:  # noqa: BLE001
            cw = {"status": "error", "message": f"{type(e).__name__}"}
    draft_start = ({"status": "ok", "t_s": cw["start"]["t_s"]} if cw and cw.get("status") == "ok" and cw.get("start")
                   else {"status": (cw or {}).get("status", "not_available"), "t_s": None})
    draft_end = {"status": "ok" if cw and cw.get("status") == "ok" else (cw or {}).get("status", "not_available"),
                 "ends": {k: (v or {}).get("t_s") for k, v in ((cw or {}).get("ends") or {}).items()}}
    # hold layer: contacts, moves, hold-based start and end (D-072, D-073, D-088); only when the stage ran
    stage = holds_route.read_contacts(clip_dir)
    lay = layout_for(clip_dir, "hold_layer") if stage is not None else layout_for(clip_dir)
    g["layout"] = layout_view(lay)
    hold_start = hold_end = {"status": "not_available", "t_s": None, "reason": NO_HOLDS}
    if stage is None:
        g["contacts"] = {"status": "not_available", "reason": NO_HOLDS, "events": []}
        g["moves"] = {"status": "not_available", "reason": NO_HOLDS, "hand_moves": None}
        hold_pauses = {"status": "not_available", "reason": NO_HOLDS}
    else:
        ev = [{"limb": LIMB_OF[c["limb"]], "hold_id": c["hold_id"], "hold_class": c["class"], "start_frame": c["start_frame"],
               "end_frame": c["end_frame"], "start_s": c["start_s"], "end_s": round(c["start_s"] + c["duration_s"], 3),
               "provenance": c["provenance"]} for c in stage if c["limb"] in LIMB_OF]
        g["contacts"] = {"status": "ok", "events": ev, "unknown_frames": _unknown_runs(clip_dir / "frames.csv")}
        route = holds_route.read_route(clip_dir) or {}
        d = _scorer().derive_from_contacts(ev, fps, n, g["contacts"]["unknown_frames"],
                                           {"holds": lay["holds"] if lay else [], "route_hold_ids": route.get("found_route_hold_ids") or []})
        g["moves"] = {"status": "ok", "hand_moves": d["hand_moves"], "settings": d["settings"]}
        hold_start = ({"status": "ok", "t_s": round(d["climb_start_s"], 3)} if d["climb_start_s"] is not None
                      else {"status": d["climb_start_status"], "t_s": None})
        f = d["finish"]
        hold_end = {"status": "ok", "t_s": round(f["time_s"], 3)} if f.get("time_s") is not None else {"status": f["status"], "t_s": None}
        hold_pauses = {"status": "not_available", "reason": "The hold-based pause (D-072 item 10) is not wired into the app yet."}
    g["start"] = {"hold_based": hold_start, "pose_only_draft": draft_start}
    g["end"] = {"hold_based": hold_end, "pose_only_draft": draft_end}
    hs = pauses.hips_still_spans(clip_dir) if (clip_dir / "frames.csv").exists() else {"status": "not_available", "spans": []}
    g["pauses"] = {"hold_based": hold_pauses,
                   "hips_still_spans": {"status": hs.get("status"), "note": "pose only, hidden in the review (OD-41, D-089)",
                                        "spans": [{"start_s": s["start_s"], "end_s": s["end_s"]} for s in hs.get("spans", [])]}}
    return g


def guess_with_compare(clip: dict, clip_dir: Path, lab: dict) -> dict:
    """The guess plus the counts and per-item tags of this labelling against it (the scorer's own function)."""
    g = system_guess(clip, clip_dir)
    try:
        cmp = _scorer().score_clip(lab, g)
    except Exception as e:  # noqa: BLE001
        cmp = {"error": f"{type(e).__name__}: {e}"[:200]}
    return {"guess": g, "compare": cmp, "labelling": lab}
