"""Hold layer plumbing (CONTRACT.md 0.2.0, section 10): holds, route, contacts, route correction. EXPLORATORY.

Switched off: the holds_route stage runs only when all five parameters in app/config/hold_layer.json are set. They are
unset (null), so the stage is 'skipped'. Nothing here sets, suggests or sweeps a value (CLAUDE.md rule 9), and no
hold or route accuracy is claimed. Wired to the existing modules, unedited:
  layout     helpers/hold_layout.py (hold_detection D-022/D-049 arm B by path; hold_contact.build_layout D-046)
  contacts   hold_contact.contact_timeline / events_from_timeline (D-018, D-046; tier-3 and unavailable stay unknown)
  route      hold_contact.route_from_start_holds (D-019, D-045, D-047)
Files written in the clip folder: reference.jpg, holds.json, route.json, contacts.csv. The user's route correction is the
`route` part of corrections.json (job 7, contract 0.8.0; corrections.py): marked "corrected by you", never an accuracy
label (D-090), and never an input to any whole-clip measure. It does change the hold-based numbers that rest on the route
(the top hold in the Moves tab, D-097). A route_correction.json written before 0.8.0 is still read.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from . import paths

PARAM_KEYS = ("contact_margin_sqrt_area", "min_contact_duration_s", "second_start_window_s", "colour_cutoff_delta_e",
              "cluster_radius_k")
CONTACT_COLUMNS = ["hold_id", "limb", "class", "start_frame", "end_frame", "start_s", "duration_s", "provenance"]
CORRECTIONS_FILE = "corrections.json"          # job 7: every climber correction (corrections.py)
LEGACY_ROUTE_FILE = "route_correction.json"     # 0.2.0 to 0.7.0: the route correction alone


def config() -> dict:
    return paths.load_json(paths.CONFIG_DIR / "hold_layer.json")


def params() -> dict:
    p = config().get("params") or {}
    return {k: p.get(k) for k in PARAM_KEYS}


def unset_params() -> list[str]:
    return [k for k, v in params().items() if v is None]


def enabled() -> bool:
    return not unset_params()


def layout(video: Path, boxes, first_free_frame, work: Path) -> dict:
    """Seam (tests replace it): runs helpers/hold_layout.py; returns the parsed layout.json or {'error': ...}."""
    import numpy as np
    from . import run_clip
    np.save(work / "hold_boxes.npy", boxes)
    ckpt = paths.REPO / config()["detector_checkpoint"]
    if not ckpt.exists():          # job 9 (D-100): a missing checkpoint is named, never looked up or downloaded
        return {"error": f"hold detector checkpoint missing: {config()['detector_checkpoint']} (gitignored; the hold layer needs it)"}
    res = run_clip._helper("hold_layout.py", [str(video), str(work / "hold_boxes.npy"),
                                              str(-1 if first_free_frame is None else int(first_free_frame)), str(work), str(ckpt)])
    if "error" in res:
        return res
    data = json.loads((work / "layout.json").read_text())
    if (work / "reference.jpg").exists():
        (work / "reference.jpg").replace(work.parent / "reference.jpg")
    return data


def _holds(data: dict):
    import hold_contact as hc
    return [hc.Hold(h["id"], h["cls"], [tuple(p) for p in h["polygon"]], h["conf"], h.get("source_frame"),
                    tuple(h["centroid"]), h["area"], tuple(h["lab"]) if h.get("lab") else None) for h in data["holds"]]


def run_stage(out_dir: Path, video: Path, boxes, first_free_frame, filled: dict, timestamps: list[float]) -> dict:
    """Layout -> contact timeline -> events -> route; writes holds.json, route.json, contacts.csv. Requires enabled()."""
    import hold_contact as hc
    p = params()
    if any(v is None for v in p.values()):
        raise ValueError("hold layer parameters are unset")
    work = Path(out_dir) / "work"
    data = layout(video, boxes, first_free_frame, work)
    if "error" in data:
        raise RuntimeError(data["error"])
    holds = _holds(data)
    timeline = hc.contact_timeline(holds, filled, p["contact_margin_sqrt_area"])
    events, stats = hc.events_from_timeline(holds, timeline, timestamps, p["min_contact_duration_s"])
    route = hc.route_from_start_holds(holds, events, timeline, p["second_start_window_s"], p["colour_cutoff_delta_e"],
                                      p["cluster_radius_k"])
    write_outputs(out_dir, data, events, route, stats, p)
    return {"n_holds": len(holds), "n_events": len(events), "route_status": route["status"]}


def write_outputs(out_dir: Path, data: dict, events, route: dict, stats: dict, p: dict) -> None:
    out_dir = Path(out_dir)
    paths.write_json_atomic(out_dir / "holds.json", {
        "schema_version": "0.2", "exploratory": True, "layout_source": data.get("layout_source"),
        "frame_index": data.get("frame_index"), "coordinate_space": "upright_pixels",
        "holds": [{"id": h["id"], "class": h["cls"], "polygon": h["polygon"], "centroid": h["centroid"], "conf": h["conf"]}
                  for h in data["holds"]]})
    paths.write_json_atomic(out_dir / "route.json", {
        "schema_version": "0.2", "exploratory": True, "status": route["status"], "start_holds": route["start_holds"],
        "route_hold_ids": route["route_hold_ids"], "finish_hold": route["finish_hold"],
        "progress_holds": route["progress_holds"], "furthest_hold": route["furthest_hold"],
        "params": p, "unknown_share": stats.get("unknown_share"), "short_dropped": stats.get("short_dropped")})
    with open(out_dir / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(CONTACT_COLUMNS)
        for e in events:
            w.writerow([e.hold_id, e.limb, e.class_name, e.start_frame, e.end_frame, round(e.start_s, 3),
                        round(e.duration_s, 3), e.provenance])


# ------------------------------------------------------------------ reading (API)

def read_route(clip_dir: Path) -> dict | None:
    """route.json with the user's correction applied on top. 'found_*' keep what the app found."""
    clip_dir = Path(clip_dir)
    p = clip_dir / "route.json"
    if not p.exists():
        return None
    r = paths.load_json(p)
    corr = route_correction(clip_dir)
    found_route, found_start = list(r.get("route_hold_ids") or []), list(r.get("start_holds") or [])
    route, start = list(found_route), list(found_start)
    if corr:
        route = [i for i in route if i not in set(corr.get("remove", []))] + [i for i in corr.get("add", []) if i not in route]
        if corr.get("start_holds") is not None:
            start = list(corr["start_holds"])
    return {**r, "found_route_hold_ids": found_route, "found_start_holds": found_start, "route_hold_ids": sorted(route),
            "start_holds": start, "corrected": bool(corr), "corrected_by_you": bool(corr), "correction": corr}


def route_correction(clip_dir: Path) -> dict | None:
    """The route part of corrections.json, else a legacy route_correction.json, else None."""
    clip_dir = Path(clip_dir)
    p = clip_dir / CORRECTIONS_FILE
    if p.exists():
        part = paths.load_json(p).get("route")
        if part is not None:
            return part
    q = clip_dir / LEGACY_ROUTE_FILE
    return paths.load_json(q) if q.exists() else None


def read_contacts(clip_dir: Path) -> list[dict] | None:
    p = Path(clip_dir) / "contacts.csv"
    if not p.exists():
        return None
    out = []
    with open(p, newline="") as f:
        for r in csv.DictReader(f):
            out.append({"hold_id": int(r["hold_id"]), "limb": r["limb"], "class": r["class"], "start_frame": int(r["start_frame"]),
                        "end_frame": int(r["end_frame"]), "start_s": float(r["start_s"]), "duration_s": float(r["duration_s"]),
                        "provenance": r["provenance"]})
    return out


def validate_correction(body: dict, hold_ids: set[int]) -> dict:
    """{'add': [ids], 'remove': [ids], 'start_holds': [ids] | null}; every id must be a hold of the layout."""
    out = {}
    for k in ("add", "remove", "start_holds"):
        v = body.get(k, [] if k != "start_holds" else None)
        if v is None and k == "start_holds":
            out[k] = None
            continue
        if not isinstance(v, list) or not all(isinstance(i, int) and not isinstance(i, bool) and i in hold_ids for i in v):
            raise ValueError(f"{k} must be a list of hold ids from holds.json")
        out[k] = sorted(set(v))
    if set(out["add"]) & set(out["remove"]):
        raise ValueError("a hold cannot be both added and removed")
    return out
