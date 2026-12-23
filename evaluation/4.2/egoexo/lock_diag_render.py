"""Ego-Exo4D smoke test, box-only overlays (D-037, EXPLORATORY diagnostic; no rule changed; not viewed by the assistant).

Usage: ~/venvs/climbanalytics-np232/bin/python -I lock_diag_render.py

Writes two videos OUTSIDE the repo (~/lab22-data/smoke/, files mode 600), no pose:
- overlay_boxes_uniandes_264_end.mp4: frames 264 to the end; every cached detector box at confidence >= 0.1, GREEN if the
  unchanged gated lock (D-027) accepted it, RED if not (gated); a white cross marks the lock's last accepted centre and
  a white circle the gate radius (0.25 x h_ref).
- overlay_boxes_minnesota_440_720.mp4: frames 440 to 720; every cached box at confidence >= 0.05, colour by band:
  0.05-0.1 blue, 0.1-0.5 orange, >= 0.5 green.
Frame number and time in seconds are drawn top-left; a box touching the frame border (tolerance 2 px) is DASHED, others solid.
Boxes are the 0.05-floor cache of evaluation/lock_rule/cache_boxes.py. Prints counts only.
"""
import csv, os, sys
from collections import defaultdict
from pathlib import Path
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)
REPO = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(REPO))
import cv2  # noqa: E402
from person_lock import Box, LockParams, LockState, select_climber_box, _reference_height  # noqa: E402
SMOKE = Path.home() / "lab22-data" / "smoke"
assert not str(SMOKE.resolve()).startswith(str(REPO.resolve()))
P = LockParams(conf_main=0.5, gate_g0=0.25, gate_v=0.0, size_s=1.75, size_k=10, conf_rescue=0.1, release_n=None)
GREEN, RED, BLUE, ORANGE, WHITE = (0, 200, 0), (0, 0, 255), (255, 120, 0), (0, 165, 255), (255, 255, 255)

TOL = 2   # px; a box touching the frame border within this tolerance is drawn dashed


def touches(b, W, H):
    return b.x <= TOL or b.y <= TOL or b.x + b.w >= W - TOL or b.y + b.h >= H - TOL


def dashed_rect(fr, x0, y0, x1, y1, col, th=2, dash=8):
    for (a, b, c, d) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        L = max(abs(c - a), abs(d - b)); n = max(L // dash, 1)
        for i in range(0, n, 2):
            p, q = i / n, min((i + 1) / n, 1)
            cv2.line(fr, (int(a + (c - a) * p), int(b + (d - b) * p)), (int(a + (c - a) * q), int(b + (d - b) * q)), col, th)


def load(uni):
    b = defaultdict(list)
    for r in csv.DictReader(open(SMOKE / f"box_cache_{uni}" / "cam03_boxes.csv", newline="")):
        if r["box_idx"] != "-1":
            b[int(r["frame_idx"])].append(Box(float(r["x"]), float(r["y"]), float(r["w"]), float(r["h"]), float(r["conf"])))
    return b

def render(uni, first, last, name, mode):
    boxes = load(uni); cap = cv2.VideoCapture(str(SMOKE / f"in_{uni}" / "cam03.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS); W, H = int(cap.get(3)), int(cap.get(4)); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    last = min(last, n - 1)
    wr = cv2.VideoWriter(str(SMOKE / name), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    st = LockState(); written = nb = 0
    for t in range(last + 1):
        ok, fr = cap.read()
        if not ok: break
        before = st
        chosen, st, info = select_climber_box(boxes.get(t, []), st, P)
        if t < first: continue
        floor = 0.1 if mode == "lock" else 0.05
        for b in boxes.get(t, []):
            if b.conf < floor: continue
            if mode == "lock":
                col = GREEN if (chosen is not None and b is chosen) else RED
            else:
                col = BLUE if b.conf < 0.1 else (ORANGE if b.conf < 0.5 else GREEN)
            if touches(b, W, H):
                dashed_rect(fr, int(b.x), int(b.y), int(b.x + b.w), int(b.y + b.h), col)
            else:
                cv2.rectangle(fr, (int(b.x), int(b.y)), (int(b.x + b.w), int(b.y + b.h)), col, 2)
            cv2.putText(fr, f"{b.conf:.2f}", (int(b.x) + 2, int(b.y) + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, col, 1, cv2.LINE_AA)
            nb += 1
        cv2.putText(fr, f"frame {t}  {t / fps:.2f} s", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(fr, f"frame {t}  {t / fps:.2f} s", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1, cv2.LINE_AA)
        txt = f"frame {t}"
        if mode == "lock" and before.center is not None:
            cx, cy = int(before.center[0]), int(before.center[1]); hr = _reference_height(before, P.size_k)
            cv2.drawMarker(fr, (cx, cy), WHITE, cv2.MARKER_CROSS, 16, 2)
            cv2.circle(fr, (cx, cy), int(P.gate_g0 * hr), WHITE, 1, cv2.LINE_AA)
            txt += f"  lock gap {before.gap}  green=accepted red=gated  cross=last accepted centre, circle=gate"
        if mode != "lock":
            txt += "  blue 0.05-0.1  orange 0.1-0.5  green >=0.5"
        cv2.putText(fr, txt, (6, H - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.4, WHITE, 1, cv2.LINE_AA)
        wr.write(fr); written += 1
    wr.release(); cap.release(); os.chmod(SMOKE / name, 0o600)
    print(f"{uni}: wrote {written} frames, {nb} boxes drawn")

render("uniandes", 264, 10**9, "overlay_boxes_uniandes_264_end.mp4", "lock")
render("minnesota", 440, 720, "overlay_boxes_minnesota_440_720.mp4", "bands")
