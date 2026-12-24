# Join notes (back end + front end), 2026-12-24

Written inside `app/` because the join was limited to this folder. `DECISIONS.md` and `docs/DISSERTATION_NOTES.md` (CLAUDE.md rules 2 and 11) are outside `app/` and were NOT edited: the entries below are drafts for the author to move there.

## Draft DECISIONS entries (all `proposed`)

1. **Camera-motion warning cut-off: net drift at least 10% of video height (upright pixels).** The author's choice, made after seeing five own clips (one with real camera movement; recorded net drifts 14.6, 39.2, 56.8, 49.6 and 708.6 px on a 1920 px height). No literature source. Stored in `app/config/checks.json` with `"provisional": true`. Not validated. The per-frame cut-off key was removed (nothing used it). `value` of the check is now net drift as a share of the height.
2. **Second-person check: warn only if the person-lock log (`<clip>_lock.csv`) has a row.** The author's choice. Otherwise info (share of frames with an unused detection at confidence 0.25 or above, from `n_person_boxes`), otherwise ok. No new threshold. Refines the earlier back-end choice (BACKEND_NOTES item 4).
3. **Measure catalogue and tag meanings (`app/config/measure_catalogue.json`, draft).** One sentence each for "shows" and "cannot say" per measure, taken from D-003, D-004a, D-008, D-035 (limits a and d), D-036 and D-060. Tag meanings are the author's draft wording. The Method page shows the catalogue; the status tag next to each measure comes from the first finished clip (the catalogue holds no status). Engineering choice, no literature source.
4. **No cancel endpoint.** Cancel is a confirmed delete, labelled "Cancel and delete". The server refuses to delete a clip while its job is running (409 `job_running`), so on a running clip the button shows the server's message instead of cancelling (see "Open" below).
5. **Front end reads a joint as filled only for tiers 1 to 3; tier 4, tier 3 and the face points' empty tier have no position and are not drawn.** Checked against the real server output (CONTRACT 4a).
6. **Chart tag:** the pelvis-speed chart takes the status of `pelvis_speed_median`; if the measure is missing it shows Not available.

## Environment, not code

- `validation/weights/yolov8l-pose.pt` is gitignored and was missing in this worktree. It was linked (symlink, untracked) to the file in the main checkout so the pose stage could run. No tracked file was changed.

## Open (for the author)

- Cancel on a running clip fails with the server's "being processed" message. A real cancel needs a cancel endpoint (a scope decision for the back end).
- The Method page tag of each measure is borrowed from the first finished clip. If the author wants the catalogue to carry a status, `measure_status.json` could be merged into it.
