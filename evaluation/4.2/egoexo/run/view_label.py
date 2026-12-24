"""Burns the frame number and time into a copy of a cam03 clip so the author can see which frame is on screen (D-061, viewing aid).
Usage: python view_label.py <in.mp4> <out.mp4> <last_accepted_frame> <first_rejected_frame> [<boxes.csv> <list_no>]
With boxes.csv (list_no,frame,kind,x,y,w,h; made from the CSF outputs) the ACCEPTED box (the one the pipeline follows) is drawn in green and any REJECTED box in red.
Top-left: 'frame N  t S s' on every frame. Bottom: the two frame numbers of interest. The frame where the box was last accepted gets a green
border and the first rejected frame a red border (all frames from the first rejected frame on get a thin red top bar). Re-encoded to H.264 for
QuickTime with ffmpeg. The assistant never runs this on Ego-Exo4D video; the author's script does."""
import csv, collections, subprocess, sys, tempfile, os
import cv2

src, dst, last, first = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
boxes = collections.defaultdict(list)
if len(sys.argv) > 6:
    for r in csv.DictReader(open(sys.argv[5])):
        if r["list_no"] == sys.argv[6] and r["x"] != "":
            boxes[int(r["frame"])].append((r["kind"], [float(r[k]) for k in ("x", "y", "w", "h")]))
cap = cv2.VideoCapture(src); fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
tmp = tempfile.mktemp(suffix=".mp4", dir=os.path.dirname(dst))
out = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
n = 0
while True:
    ok, f = cap.read()
    if not ok: break
    for kind, (bx, by, bw, bh) in boxes.get(n, []):
        col = (0, 200, 0) if kind == "acc" else (0, 0, 255)
        cv2.rectangle(f, (int(bx), int(by)), (int(bx + bw), int(by + bh)), col, 2)
        cv2.putText(f, "followed" if kind == "acc" else "rejected", (int(bx), max(12, int(by) - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1, cv2.LINE_AA)
    txt = f"frame {n}   t {n / fps:.2f} s"
    cv2.rectangle(f, (0, 0), (300, 34), (0, 0, 0), -1)
    cv2.putText(f, txt, (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.rectangle(f, (0, h - 30), (w, h), (0, 0, 0), -1)
    same = last == first        # no rejected box in the take: nothing is marked, the whole clip is to be judged
    cv2.putText(f, "no box was rejected in this take (green box = followed)" if same else f"box last accepted: frame {last}   first rejected: frame {first}", (6, h - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    if n >= first and not same: cv2.rectangle(f, (0, 36), (w, 42), (0, 0, 255), -1)
    if n == last and not same:
        cv2.rectangle(f, (0, 0), (w - 1, h - 1), (0, 200, 0), 8); cv2.putText(f, "LAST ACCEPTED", (6, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 200, 0), 2, cv2.LINE_AA)
    if n == first and not same:
        cv2.rectangle(f, (0, 0), (w - 1, h - 1), (0, 0, 255), 8); cv2.putText(f, "FIRST REJECTED", (6, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2, cv2.LINE_AA)
    out.write(f); n += 1
cap.release(); out.release()
r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", tmp, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", dst])
os.remove(tmp)
print(f"labelled {n} frames" if r.returncode == 0 else "ffmpeg encode failed")
sys.exit(r.returncode)
