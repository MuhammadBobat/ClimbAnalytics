# DRAFT — for review only. Not applied to DECISIONS.md.

If you want this logged, here is a draft addendum to D-016 (or a new
standalone entry, your call — D-016 already covers MediaPipe-for-feet, this
is a related but distinct question: MediaPipe z for depth, not feet for
localisation). I have not picked which; that's a decision for you, not me to
make silently.

---

**Addendum/new entry draft (2026-10-07): BlazePose z-signal feasibility spike**

**Decision:** Not yet decided — this is a feasibility spike, not an adoption.
Ran MediaPipe PoseLandmarker (BlazePose GHUM, "heavy", `mediapipe==0.10.35`)
on 5 own-gym clips (first 100 frames each, matching the saved ViTPose-L
range) to check whether its z-values could give a usable distance-to-wall
signal. Full numbers in `experiments/blazepose_z_spike/REPORT.md`.

**Findings (all from actual runs against own footage):**
- 2D agreement with ViTPose-L: median 8.8-21.5px across 5 clips (1 outlier,
  IMG_2420, localised to left hip/ankle, unexplained).
- z-signal is not pure noise (qualitatively right-direction in one
  visually-checked frame; stable hip-stationary segments show modest jitter,
  0.01-0.08 world-units range) but also not validated against any ground
  truth — no accuracy claim is supportable yet.
- Raw z needs smoothing before any downstream use: one clip (IMG_2412)
  showed 13 sign flips in 100 frames on a torso-lean-z signal, confirmed by
  direct frame inspection to be noise around zero, not real postural
  reversals.

**Rationale:** per CLAUDE.md rule 9, no number here is estimated — all from
`experiments/blazepose_z_spike/`'s own scripts, run against real footage.

**Source(s):** this spike (`experiments/blazepose_z_spike/REPORT.md`,
2026-10-07). No published z-accuracy figure for climbing exists (noted as a
gap in the original task brief, not newly discovered here).

**Status:** proposed — **explicitly not an adoption decision.** Needs real
ground truth (side-camera clips or tape-measured static poses) before any
stronger claim. 3D lifting (MotionBERT/MeTRAbs) remains out of scope and was
not touched by this spike.
