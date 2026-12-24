"""Empty-wall scan for one clip (CONTRACT.md section 6, check `empty_wall_start`).

Calls the existing scan `scan_person_free` of evaluation/0.5.7_0.5.9/run_clip.py unedited (YOLOv8n, person class,
confidence 0.25, first 300 frames, stops at the first frame with no person: the opening_frame_check criterion, D-045).
Run with the pipeline python. Last stdout line is one JSON object.

  python scan_empty_wall.py <video>
"""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))


def main(video: str) -> dict:
    # overnight phase 9: ultralytics downloads a missing yolov8n.pt from the internet by itself; the app must not, so a
    # missing file gives the documented 'unknown' result instead (start.sh warns about it)
    weights = REPO / "validation" / "weights" / "yolov8n.pt"
    if not weights.exists():
        return {"error": f"weights missing: {weights.relative_to(REPO)} (see app/README.md, Install)"}
    spec = importlib.util.spec_from_file_location("run_clip_057", REPO / "evaluation" / "0.5.7_0.5.9" / "run_clip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    import hold_contact as hc
    flags = mod.scan_person_free(Path(video))
    first_free = hc.first_person_free_frame(flags)
    return {"first_free_frame": first_free, "frames_scanned": len(flags), "max_scan": mod.SCAN_FRAMES,
            "person_conf": mod.PERSON_CONF}


if __name__ == "__main__":
    try:
        out = main(sys.argv[1])
    except Exception as exc:   # reported to the caller as result "unknown"
        out = {"error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(out))
