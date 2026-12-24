"""
Pelvis moving/static labelling tool (step 4.3/4.4 check; local tool for the author; D-004, D-014). NOT a pipeline module.

Plays a clip with the frame number shown. The author marks, by key press, where the pelvis starts to be "moving", "static" or "unlabelled"
(a label holds from its frame until the next mark). Only FRAME INTERVALS are saved, to ~/lab22-data/labels/<name>.json (outside the repo;
labels are never committed). Works on own clips and Ego-Exo4D takes; for takes it is for the author's own eyes on the author's own machine:
nothing but frame numbers is saved (no path, no id, no frame content), and the assistant never runs it on footage.

  python validation/label_pelvis.py --video PATH --name LABEL_NAME [--fps-play 30]
Keys:  SPACE play/pause   a / d  -1 / +1 frame   z / c  -10 / +10 frames   j / l  -100 / +100 frames
       m  moving from this frame     s  static from this frame     x  unlabelled from this frame
       u  undo last mark             w  save                       q  save and quit (resume later by running again with the same --name)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

LABEL_DIR = Path.home() / "lab22-data" / "labels"
MOVING, STATIC, NONE = "moving", "static", "none"
LABELS = (MOVING, STATIC, NONE)


class LabelSession:
    """Marks = [(frame, label)], at most one per frame; the label at frame f is that of the last mark at or before f (none before the first)."""

    def __init__(self, n_frames: int, marks=None):
        self.n = int(n_frames)
        self.marks: list[tuple[int, str]] = sorted((int(f), l) for f, l in (marks or []))
        self._undo: list[list[tuple[int, str]]] = []

    def mark(self, frame: int, label: str):
        if label not in LABELS or not 0 <= frame < self.n:
            raise ValueError("bad label or frame")
        self._undo.append(list(self.marks))
        self.marks = [m for m in self.marks if m[0] != frame] + [(frame, label)]
        self.marks.sort()

    def undo(self) -> bool:
        if not self._undo:
            return False
        self.marks = self._undo.pop()
        return True

    def label_at(self, frame: int) -> str:
        cur = NONE
        for f, l in self.marks:
            if f <= frame:
                cur = l
            else:
                break
        return cur

    def intervals(self) -> list[tuple[int, int, str]]:
        """[(first, last, label)] for moving and static stretches only (inclusive frames)."""
        out = []
        for i, (f, l) in enumerate(self.marks):
            last = (self.marks[i + 1][0] - 1) if i + 1 < len(self.marks) else self.n - 1
            if l != NONE and last >= f:
                if out and out[-1][2] == l and out[-1][1] == f - 1:
                    out[-1] = (out[-1][0], last, l)       # same label continues: one interval
                else:
                    out.append((f, last, l))
        return out


def label_path(name: str) -> Path:
    p = (LABEL_DIR / f"{name}.json").resolve()
    if LABEL_DIR.resolve() not in p.parents:
        raise ValueError("labels are saved only under ~/lab22-data/labels/")
    return p


def save(session: LabelSession, name: str, directory: Path | None = None) -> Path:
    p = label_path(name) if directory is None else (Path(directory) / f"{name}.json")
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = {"n_frames": session.n, "marks": [[f, l] for f, l in session.marks], "intervals": [[a, b, l] for a, b, l in session.intervals()]}
    p.write_text(json.dumps(data))
    return p


def load(name: str, n_frames: int, directory: Path | None = None) -> LabelSession:
    p = label_path(name) if directory is None else (Path(directory) / f"{name}.json")
    if p.exists():
        d = json.loads(p.read_text())
        if d["n_frames"] != n_frames:
            raise ValueError(f"saved labels are for {d['n_frames']} frames, the video has {n_frames}")
        return LabelSession(n_frames, d["marks"])
    return LabelSession(n_frames)


def run(video: str, name: str, fps_play: float):
    import cv2
    cap = cv2.VideoCapture(video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if n <= 0:
        raise SystemExit("cannot read the video")
    s = load(name, n)
    cur, playing = (s.marks[-1][0] if s.marks else 0), False
    win = "pelvis labels"
    colour = {MOVING: (0, 200, 0), STATIC: (200, 120, 0), NONE: (160, 160, 160)}
    while True:
        cap.set(cv2.CAP_PROP_POS_FRAMES, cur)
        ok, img = cap.read()
        if not ok:
            cur, playing = max(0, cur - 1), False
            continue
        lab = s.label_at(cur)
        cv2.putText(img, f"frame {cur}/{n - 1}   {lab.upper()}   marks {len(s.marks)}   {'PLAY' if playing else 'PAUSE'}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, colour[lab], 2)
        cv2.imshow(win, img)
        k = cv2.waitKey(int(1000 / fps_play) if playing else 0) & 0xFF
        if k == 255 and playing:
            cur = min(n - 1, cur + 1)
            continue
        ch = chr(k) if k != 255 else ""
        step = {"a": -1, "d": 1, "z": -10, "c": 10, "j": -100, "l": 100}.get(ch)
        if step is not None:
            cur, playing = min(n - 1, max(0, cur + step)), False
        elif ch == " ":
            playing = not playing
        elif ch in ("m", "s", "x"):
            s.mark(cur, {"m": MOVING, "s": STATIC, "x": NONE}[ch])
        elif ch == "u":
            s.undo()
        elif ch == "w":
            save(s, name)
        elif ch == "q":
            print("saved", save(s, name))
            break
    cap.release(); cv2.destroyAllWindows()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True); ap.add_argument("--name", required=True); ap.add_argument("--fps-play", type=float, default=30.0)
    a = ap.parse_args()
    run(a.video, a.name, a.fps_play)
