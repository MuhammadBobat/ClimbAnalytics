# E1 plan: detector / tracker / pose search (evaluation/1.5)

Status: **exploratory, post hoc, not pre-registered.** Written and committed before any E1 result was computed
(the only numbers known beforehand are the author's observations and the earlier smoke test: Uniandes boxes on
245 of 1521 frames, Minnesota misses from about frame 450). New files only under `evaluation/1.5/`. No edit to
DECISIONS.md, person_lock.py or any other existing file. Existing decisions are not constraints here; where a result
contradicts one, REPORT.md says so.

## Question
Which detector + tracking rule + pose model keeps the climber for the whole climb on the two Ego-Exo4D cam03
takes, without locking onto the seated person, and does it also hold on the five own clips?

## Data
- Uniandes cam03: 1521 frames, 796x448, 30 fps. Climb window = frames 336 to 1462 (author). A seated person with
  a laptop at the left is the identity trap.
- Minnesota cam03: 970 frames, 796x448. Climb ends at about frame 598; start unknown, so the window is
  **frames 0 to 598 (start unknown; scored from frame 0)**.
- Own clips (IMG_2412, 2416, 2417, 2419, 2420; 1920x1080): the whole clip is the window; used only for the
  finalist re-run (step 6).
- Ground truth: `~/lab22-data/labels/` does not exist, and `label_climber.py` / `score_lock.py` do not exist. **No
  ground truth: proxy metrics only.** `claude/PROJECT_PLAN.md` does not exist either.
- Licence: no Ego-Exo4D frames, screenshots, take ids, participant ids or commentary text in the repo or report;
  counts, field names, file names and sizes only. Frames are never viewed. Caches, weights and videos stay in
  `~/lab22-data/exp/`.

## Search space
Stage A (two takes only; boxes cached once per detector at confidence floor 0.05, then every tracking rule is
replayed from the cache):
- Detectors: YOLOv8 n/s/m/l at 640 and 1280; YOLO11 n/s/m/l at 640 and 1280 and YOLO12 n/s/m/l (if ultralytics
  ships the weights); RT-DETR-l and -x at 640; YOLOv8-pose n/s/m/l at 640 and 1280 (person boxes only in stage A);
  RTMDet / YOLOX person detectors through rtmlib (if they load). Anything that will not install or load is skipped
  with a one-line note.
- Tracking rules, replayed from the cache (T = rule family; parameters are listed in `ledger.csv`):
  - T0 legacy (highest-confidence box when unlocked, else nearest to the last centre; conf_main 0.5).
  - T1 gated lock of `person_lock.py` (D-027 current values g0=0.25, s=1.75, K=10, rescue 0.1, release off), and
    variants: conf_main in {0.25, 0.5}, g0 in {0.25, 0.5, 1.0}, rescue on/off, release_n in {off, 30, 90}.
  - T2 ByteTrack (ultralytics `BYTETracker` fed the cached boxes), climber = one track id, re-acquired after the
    track buffer, as in `evaluation/lock_rule/bytetrack_reference.py`; variants: track_buffer {30, 90},
    high threshold {0.25, 0.5}.
  - Acquisition variant for T1 and T2: first/re-acquired box = highest confidence, or tallest box.
- Stage B (pose; only the best 2 or 3 stage A results): ViTPose-L (baseline, HuggingFace route of D-011),
  RTMPose-x whole-body 133 keypoints (rtmlib / onnx; its first 17 are COCO body), YOLOv8-pose end to end; and the
  "box from the previous skeleton" tracking rule (previous skeleton extent expanded by 25 %, falling back to the
  stage A tracked box when fewer than 6 joints are at or above 0.3).
- Every (detector, size, tracker rule, parameter set, acquisition, pose model) tried is one row in `ledger.csv`;
  the report states the total.

## Metrics (deterministic, per take, computed from the tracker output only; no filling or smoothing)
- A frame is *tracked* if the combination outputs a box for it.
- **Coverage** = tracked window frames / window frames.
- **Gap** = maximal run of untracked window frames. **Longest gap**; **gaps over 20** (the D-030 fill limit).
- **Identity-switch flag** = between two consecutive tracked boxes g frames apart, the centre distance exceeds
  0.5 x h_recent x min(g, 10), with h_recent = median height of the previous 10 tracked boxes. The number of flags
  in the window is counted.
- **Seated-person cluster** (found from boxes OUTSIDE the window only, so a climber resting on the wall cannot
  define it): Uniandes frames 0 to 335 and 1463 to 1520; Minnesota frames 599 to 969 only (before 599 is never
  used because the climb start is unknown). Boxes from ALL stage A caches pooled (so the cluster does not depend on
  the detector being judged), confidence >= 0.3. Greedy clustering of box centres: a seed box, members within
  0.3 x seed height of the seed centre with height ratio in [0.7, 1.4]; a cluster is kept only if it has members
  in at least 100 distinct outside-window frames. Cluster region = median centre, radius 0.3 x median height, height
  ratio [0.7, 1.4]. The cluster stats (centre, size, aspect, frame count; no images) are written to
  `clusters_<take>.csv`. If no cluster is found for a take, that is reported and the criterion is vacuous for that
  take. Tracked frames inside the region are counted in the window.
- **Run time** = ms per frame of the detector (and of the tracker replay, negligible) measured on this machine
  (Apple silicon, MPS if usable), so only relative.
- Pose (stage B): share of window frames with both hips and both shoulders at or above 0.3 (confidence scales
  differ between models, so the 0.3 line is not comparable across them); frame-to-frame jitter = step of each of the
  four trunk joints between consecutive present frames divided by that frame's torso length (shoulder midpoint to
  hip midpoint), reported as median and 95th percentile; ms per frame. **Pose accuracy against ground truth is
  untested (D-010).**

## Pass mark and ranking rule (fixed before any result; the author's amendments are included)
A combination **passes** only if, on every take scored, ALL THREE hold:
1. no gap over 20 frames (D-030 limit);
2. zero identity-switch flags;
3. zero tracked frames inside the seated-person cluster.

Only combinations that pass all three are ranked: by coverage (mean over the two takes, higher first), then run time
(lower first). Every combination that does not pass is listed as a failure with which criterion failed and the
numbers. Own clips: criteria 1 and 2 only (no window or seated person is known there).
If NO combination passes all three, the fallback (stated now, so it is not chosen after the results) is: rank by
number of criteria passed, then coverage, then run time, and say plainly that nothing passed.
Top 2 or 3 passers go to stage B. Stage B ranks by the same three criteria applied to the skeleton box, then trunk
presence, then jitter, then run time.

## Execution rules
- Each long step is a background script writing a progress log in `~/lab22-data/exp/logs/` and saving results as it
  goes (`.part` files, a `.done` marker per finished unit); a re-run skips finished units and resumes partial ones.
- Watchdog: a unit with no new progress line for 20 minutes, or over 90 minutes of wall time, is killed, noted in
  the ledger as "killed: no progress", and the next unit starts.
- Disk: free space is checked before every download; at least 10 GB stays free; weights and caches that are not
  finalists are deleted at the end and listed in the report.
- Separate virtualenv `~/venvs/e1-detectors` for new packages. The project environment (D-038) is only used to run
  ViTPose-L and is not changed.
- Commits: files by name only, under `evaluation/1.5/`; jobs/, CSF3_GUIDE.md, ego-exo.md, experiments/ and other
  sessions' hunks stay out. The project hook rejects co-author lines, so none is added.
- `docs/DISSERTATION_NOTES.md` (CLAUDE.md rule 11) is not edited because this task says no existing files are
  edited; REPORT.md ends with a notes-ready paragraph instead.

## Self-review against the task (done once, before starting)
Detector list covers YOLOv8 n/s/m/l at 640 and 1280, newer YOLO, RT-DETR, RTMDet, YOLOv8-pose with ByteTrack, RTMPose
whole-body and the ViTPose-L baseline. Trackers cover the D-027 lock, ByteTrack and the previous-skeleton box. The
ranking rule is written before results, with both author amendments. Proxies are named as proxies. Count is kept in
the ledger. Output is one REPORT.md plus scripts and CSVs, all under evaluation/1.5/.
