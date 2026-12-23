"""
E1 step 2: click-labelling tool (exploratory, post hoc). The author clicks the climber's pelvis (hip centre) on every
30th frame of the climb window; the clicks are the only ground truth E1 has.

  python label_climber.py --take uniandes            # alias uniandes_A, frames 336 to 1462 every 30th
  python label_climber.py --take minnesota           # alias minnesota_A, frames 0 to 598 every 30th

Shows ONE raw frame at a time. No detector boxes, no overlay of any tracker output, no images saved.
The only things drawn on the frame are the instruction text and a dot on your own click, for confirmation.

Keys / mouse (click in the image window):
  left click    climber's pelvis (hip centre) on this frame, then the next frame appears
  s             skip: the climber is not visible / not on the wall on this frame
  b             back one frame (its label is shown; click or s again to replace it)
  t, then click mark the seated person's position (once per take, any frame, optional; replaces an earlier mark;
                stays on the same frame afterwards)
  q             save and quit (every action is saved immediately anyway)
Re-running the same command resumes at the first frame that has no label yet.

Output: ~/lab22-data/labels/<alias>.csv with columns frame,status,x,y (status = click / skip / sitter; x, y in video
pixels; empty for skip). Numbers only, aliases only, never take ids. The tool refuses an output folder inside the repo,
iCloud, Desktop, Documents or Library.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

import cv2

REPO = Path(__file__).resolve().parents[2]
HOME = Path.home()
SMOKE = HOME / "lab22-data/smoke"
TAKES = {  # take label -> (video, first frame, last frame, default alias)
    "uniandes": (SMOKE / "in_uniandes/cam03.mp4", 336, 1462, "uniandes_A"),
    "minnesota": (SMOKE / "in_minnesota/cam03.mp4", 0, 598, "minnesota_A"),
}
STEP = 30
SCALE = 1.5
FORBIDDEN = [REPO, HOME / "Desktop", HOME / "Documents", HOME / "Library"]


def check_out_dir(p: Path) -> Path:
    """Refuse an output folder inside the repo, iCloud, Desktop, Documents or Library."""
    r = p.expanduser().resolve()
    for f in FORBIDDEN:
        f = f.resolve()
        if r == f or f in r.parents:
            raise SystemExit(f"refusing to write labels under {f} (repo, iCloud, Desktop, Documents or Library)")
    if "Mobile Documents" in r.parts or "iCloud" in "".join(r.parts):
        raise SystemExit("refusing to write labels in iCloud")
    return r


class Session:
    """Label state without any GUI, so it can be tested. Frames are the list of frames to label."""

    def __init__(self, frames: list[int], path: Path):
        self.frames = frames
        self.path = path
        self.labels: dict[int, tuple[str, float | None, float | None]] = {}
        self.sitter: tuple[int, float, float] | None = None
        self.sitter_mode = False
        self.load()
        todo = [i for i, f in enumerate(frames) if f not in self.labels]
        self.idx = todo[0] if todo else len(frames)

    # -- file --
    def load(self) -> None:
        if not self.path.exists():
            return
        for r in csv.DictReader(open(self.path)):
            f = int(r["frame"])
            if r["status"] == "sitter":
                self.sitter = (f, float(r["x"]), float(r["y"]))
            elif r["status"] == "click":
                self.labels[f] = ("click", float(r["x"]), float(r["y"]))
            elif r["status"] == "skip":
                self.labels[f] = ("skip", None, None)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".csv.tmp")
        with open(tmp, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["frame", "status", "x", "y"])
            for f in sorted(self.labels):
                s, x, y = self.labels[f]
                w.writerow([f, s, "" if x is None else f"{x:.1f}", "" if y is None else f"{y:.1f}"])
            if self.sitter:
                w.writerow([self.sitter[0], "sitter", f"{self.sitter[1]:.1f}", f"{self.sitter[2]:.1f}"])
        os.replace(tmp, self.path)

    # -- state --
    @property
    def done(self) -> bool:
        return self.idx >= len(self.frames)

    @property
    def frame(self) -> int | None:
        return None if self.done else self.frames[self.idx]

    def click(self, x: float, y: float) -> None:
        if self.done and not self.sitter_mode:
            return
        if self.sitter_mode:
            f = self.frames[min(self.idx, len(self.frames) - 1)]
            self.sitter = (f, x, y)
            self.sitter_mode = False
            self.save()
            return
        self.labels[self.frame] = ("click", x, y)
        self.idx += 1
        self.save()

    def skip(self) -> None:
        if self.done:
            return
        self.sitter_mode = False
        self.labels[self.frame] = ("skip", None, None)
        self.idx += 1
        self.save()

    def back(self) -> None:
        self.sitter_mode = False
        self.idx = max(0, self.idx - 1)

    def start_sitter(self) -> None:
        self.sitter_mode = True

    def counts(self) -> tuple[int, int, int]:
        c = sum(1 for v in self.labels.values() if v[0] == "click")
        s = sum(1 for v in self.labels.values() if v[0] == "skip")
        return c, s, len(self.frames)


def run_window(video: Path, session: Session) -> None:
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"cannot open {video}")
    win = "label climber (no detector output is shown)"
    cv2.namedWindow(win, cv2.WINDOW_AUTOSIZE)
    state = {"click": None}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            state["click"] = (x / SCALE, y / SCALE)

    cv2.setMouseCallback(win, on_mouse)
    shown = None
    img = None
    while True:
        f = session.frame if not session.done else session.frames[-1]
        if f != shown:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f)
            ok, fr = cap.read()
            if not ok:
                raise SystemExit(f"cannot read frame {f}")
            img = cv2.resize(fr, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_LINEAR)
            shown = f
        view = img.copy()
        lab = session.labels.get(f)
        if lab and lab[0] == "click":
            cv2.circle(view, (int(lab[1] * SCALE), int(lab[2] * SCALE)), 5, (0, 255, 255), -1)
        c, s, n = session.counts()
        if session.sitter_mode:
            msg = "CLICK THE SEATED PERSON now (optional marker)"
        elif session.done:
            msg = "all frames labelled - press q to quit (b to go back)"
        else:
            msg = f"frame {f}  [{min(session.idx + 1, n)}/{n}]  clicks {c}  skips {s}" + (
                "  (already " + lab[0] + ")" if lab else "")
        cv2.rectangle(view, (0, 0), (view.shape[1], 22), (0, 0, 0), -1)
        cv2.putText(view, msg, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.rectangle(view, (0, view.shape[0] - 20), (view.shape[1], view.shape[0]), (0, 0, 0), -1)
        cv2.putText(view, "click=pelvis  s=skip  b=back  t+click=seated person  q=save+quit", (6, view.shape[0] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        cv2.imshow(win, view)
        key = cv2.waitKey(30) & 0xFF
        if state["click"] is not None:
            x, y = state["click"]
            state["click"] = None
            session.click(x, y)
        elif key == ord("s"):
            session.skip()
        elif key == ord("b"):
            session.back()
        elif key == ord("t"):
            session.start_sitter()
        elif key == ord("q"):
            session.save()
            break
    cv2.destroyAllWindows()
    cap.release()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--take", choices=sorted(TAKES), required=True)
    ap.add_argument("--alias", help="label file alias (default <take>_A)")
    ap.add_argument("--labels-dir", default=str(HOME / "lab22-data/labels"))
    ap.add_argument("--video", help="override the video (used for tests)")
    ap.add_argument("--window", help="override first,last frame (used for tests)")
    a = ap.parse_args()
    video, lo, hi, alias = TAKES[a.take]
    if a.video:
        video = Path(a.video)
    if a.window:
        lo, hi = (int(v) for v in a.window.split(","))
    out_dir = check_out_dir(Path(a.labels_dir))
    path = out_dir / f"{a.alias or alias}.csv"
    frames = list(range(lo, hi + 1, STEP))
    session = Session(frames, path)
    c, s, n = session.counts()
    print(f"{path.name}: {n} frames to label, {c} clicks and {s} skips already saved", file=sys.stderr)
    run_window(video, session)
    c, s, n = session.counts()
    print(f"saved {path}: {c} clicks, {s} skips, sitter {'marked' if session.sitter else 'not marked'}", file=sys.stderr)


if __name__ == "__main__":
    main()
