# CLAUDE.md — Working Rules

This is a third-year university dissertation project (40/120 credits). Correctness, defensibility, and traceability of every design choice matter more than speed. Read `PROPOSAL.md`, `ARCHITECTURE.md`, and `DECISIONS.md` in full before writing or modifying any code.

## Non-negotiable rules

1. **Document every decision; decide small things yourself.** If a task needs a threshold, algorithm, library function or approach that `ARCHITECTURE.md` or `DECISIONS.md` does not already specify, pick the simplest option that fits the documented design, log it (rule 2), and flag it in the report so the author can overrule it. Do not stop to ask. Mark every choice with no literature source as such. Stop and ask only in the four cases listed under rule 8.

2. **Every decision made gets logged.** After settling any design choice — during this session, not retroactively — add an entry to `DECISIONS.md` using the template at the top of that file, including a source citation or an explicit "no literature source — engineering heuristic, validate empirically" if none exists. Do not fabricate or guess at a citation. Short entries are fine (what, why, source or "no literature source", status).

3. **Do not deviate from documented decisions silently — but check the Status field first, since "documented" does not mean "unconditionally fixed."** Most entries in `DECISIONS.md` are currently `proposed`, not `implemented`/`validated` — this means they are the *operative working assumption* (build against them, don't silently pick something else) but are explicitly expected to be checked against real data before being treated as final. Concretely:
   - **Pre-approved validation work is not a deviation.** Running the D-002a comparison (testing ViTPose-L vs. its documented fallback on real footage), sweeping threshold values per D-004, or checking the LDLJ formula against its primary source per D-006 are the exact next steps these entries call for — do this without asking permission first, since the entries already authorise it.
   - **A pre-approved fallback is not a deviation either.** `ARCHITECTURE.md` §2 explicitly names YOLOv8-pose as a documented fallback if ViTPose-L proves impractical — switching to it, *if the stated trigger condition is met*, only requires logging why in a new `DECISIONS.md` entry, not a separate confirmation request.
   - **Changing the substance of a `proposed` decision** for a reason not anticipated in its entry: you may do it without asking, as a new or superseding `DECISIONS.md` entry (status `proposed`) that says why, and flag it in the report. If you think a `proposed` decision is wrong on its own terms, say so and give the reason. **Stop and ask** only for the four cases under rule 8 (a deviation from a `validated` decision is the fourth).
   - Once an entry's Status is `validated`, a real deviation is a result contradicting a validated status: stop and ask. **A `Status` field is never upgraded silently** (proposed to implemented or validated needs the evidence named in the entry and the author's say-so).

4. **Stay inside scope boundaries** (`PROPOSAL.md` §7). Do not suggest or implement: real-time processing, a learned/LLM-based feedback generator, DTW-aligned attempt comparison, depth/distance-to-wall measurement, or 3D pose lifting (MotionBERT, MeTRAbs, etc.) — none of these are in scope. **Model fine-tuning/training is out of scope everywhere except the hold detector authorised by `PROPOSAL.md` §3 / `DECISIONS.md` D-017** (updated 2026-10-04, superseding this rule's earlier blanket prohibition on hold detection and fine-tuning) — do not fine-tune the pose model, train a learned feedback generator, or fine-tune anything else, even if a hold-detection-style justification seems to apply; that exception is scoped narrowly to one YOLOv8n-seg hold detector with three classes (D-022), not a general license to train models. Hold-relative analysis (contact timeline, hold-to-hold segmentation, timing/foot/balance measures, route definition and progress, hold-anchored feedback) is **in scope** as of 2026-10-07 (`DECISIONS.md` D-018, D-019) — but blocked until the four-state classifier (Phase 4) and the trained, colour-calibrated hold detector (Phase 0.5.2–0.5.5) exist, so do not build it ahead of them. Contacts that rest on stale (tier-3) keypoints are recorded as unknown, never guessed. Per-move attempt comparison by hold sequence (D-020) is a **stretch goal**: do not start it before the core pipeline and the hold-relative layer work. A 2.5D/BlazePose-z spike is optional exploration only, and must live in an isolated experiments folder, not in runtime modules. If a task seems to require fine-tuning/training outside the one named exception, or any of the other listed exclusions, stop and flag it rather than quietly implementing a workaround.

5. **Nice-to-have features (heatmap, per-move attempt comparison, `PROPOSAL.md` §6) are not core deliverables** until promoted explicitly in that file. Build the core pipeline first unless told otherwise.

6. **Cite in code, not just in the decision log.** When implementing a metric or algorithm that derives from a specific source, add a short docstring/comment referencing the `DECISIONS.md` entry ID, e.g.:
   ```python
   def classify_motion_state(pelvis_velocity, limb_velocities, threshold):
       """
       Four-state motion classifier adapted from Boulanger et al. (2015),
       using z-score thresholding per Beltrán et al.'s RGB-video method
       rather than Boulanger's cusum approach. See DECISIONS.md D-003, D-004.
       """
   ```
   Keep the comment short — the full reasoning lives in `DECISIONS.md`, not duplicated in every file.

7. **Camera assumption is load-bearing.** Every displacement/velocity-based metric assumes a fixed, perpendicular camera (D-008). Do not add homography correction, multi-camera support, or off-axis handling unless the assumption itself changes in `PROPOSAL.md` — that would be a scope change, not a bug fix.

8. **Ask only in four cases; otherwise decide, log, flag.** Stop and ask the author, with one specific question, only when: (a) the work is a **scope change** (`PROPOSAL.md` §7 or rule 4); (b) it **needs labelling** or other manual input from the author; (c) it would **delete data** (photos, footage, checkpoints, results the author has not agreed to drop); (d) a **result contradicts a `validated` status**. Everything else: decide the simplest defensible option, log it briefly (rule 2), and list it under "Decided and logged" in the report. A failed CSF job is retried by the documented resume rule; stop only if the author set a different limit.

9. **Do not fabricate empirical results.** Threshold values, accuracy numbers, and swept-parameter results must come from actually running code against real footage, not estimated or invented. If a `DECISIONS.md` entry says a value is "TBD, pending footage," leave it as a clearly marked placeholder in code (e.g. `THRESHOLD_Z = None  # TBD — see DECISIONS.md D-004a`) rather than filling in a plausible-looking number.

10. **Flag drift.** If, partway through implementation, something in `ARCHITECTURE.md` turns out not to make sense (e.g. ViTPose is too slow to be practical even offline, or the four-state model doesn't cleanly map onto 2D data), say so explicitly and propose the update as a new/superseding `DECISIONS.md` entry — don't just quietly work around it.

11. **Keep `docs/DISSERTATION_NOTES.md` current — at the end of every development step, not retroactively.** After any step that tries something, runs something, produces a result or settles a decision, update the matching topic section of `docs/DISSERTATION_NOTES.md`: what was tried (in order, with dates and commit hashes), the data and sample size, the results (as file paths, not retyped numbers), the decision ID and its status as it appears in `DECISIONS.md` (never upgraded), what the result cannot show, and the reference-register row with its verification status. Record failures and negative results too. Never record a result that did not come from a real run, or a citation that was not checked; mark unverified items as unverified. If the repo does not record something, write "not recorded in the repo" — do not reconstruct or guess. A step is not finished until its notes are updated (this complements rule 2, which covers `DECISIONS.md`).

## Pre-registration, labelling and the report format

- **Pre-registration applies only to headline results:** the known-groups test and the final detector test. Those are designed (units, rules, success criterion) and committed **before** the data are looked at; anything chosen after seeing a result is marked "not pre-registered".
- **Everything else is exploratory** and is labelled "exploratory" in the notes and in the report (sweeps, rule-setting fits, checks, comparisons). Exploratory results are never presented as tests.
- **Report format for every task: one screen, three headings.** **Done** (what changed or ran, with commit hashes and file paths). **Decided and logged** (each decision made without asking, with its `DECISIONS.md` ID). **Needs me** (at most three items, each a specific question or action; none if nothing is needed).
- **Commits:** no co-author or session lines (enforced by `.githooks/commit-msg`); add files by name; run `git fetch` before pushing; leave other sessions' uncommitted work alone.
- **Hooks:** `.githooks/` is tracked; switch it on in each clone with `git config core.hooksPath .githooks`.
- **Custom commands:** `/next-step <plan file>` runs the next step of a plan file; `/run-pipeline` runs the pipeline on all clips into a new dated folder and writes the tables (`.claude/commands/`).
