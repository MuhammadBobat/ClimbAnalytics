# Long manual tasks that should become one script each (not built yet)

Written 2026-12-21. Each item is something done by hand in several steps so far; the aim is one command, one log, one output folder. Order is by how often it is repeated.

1. **Detector chain (data -> CSF -> metrics).** Build the combined dataset (`training/build_combined_dataset.py`, `build_dataset_bv.py`), tar it, rsync to the CSF, submit the arm jobs with the resume chain (`csf_submit.sh`), poll `squeue` / `sacct`, copy checkpoints and logs back, check checksums, run the test job once, write the scores table and the notes line. Today these are typed by hand over ssh.
2. **Re-run everything in a new environment and compare.** The `evaluation/env_numpy_fix/rerun.py` + `compare_runs.py` flow, extended to take any environment and to list which stage differs and why (the frame-exclusion-list and script-version causes found on 2026-12-21 should be flagged automatically from the manifests).
3. **Full pipeline on all clips** (what `/run-pipeline` asks for): one driver that runs pose -> gaps -> gap filling -> CoM -> four-state -> immobility -> smoothness with recorded settings and writes the per-clip table.
4. **Numbered review sheets and applying the author's review.** `labelled_sheets.py`, `stage3_checking_sheets.py` and `apply_author_review.py` as one: make the sheets, write the key, parse the author's text, write the final list and the statistics.
5. **Photo calibration set-up.** `convert_srgb.py`, `split_photos.py`, `central_masks.py`, `colour_stats.py` as one chain with the author's join list and review file as inputs.
6. **Notes and gaps update.** Insert a numbered notes item and gaps rows into `docs/DISSERTATION_NOTES.md` from a small YAML/JSON file (today done with ad hoc Python each time, with care not to touch another session's uncommitted lines).
7. **Partial commits.** A helper that stages only named hunks or files over a dirty working tree (the HEAD-plus-my-changes blob method used for `DECISIONS.md` and the notes), so another session's uncommitted edits are never committed.
8. **Ego-Exo4D step 1** (metadata only, other session's work, listed so it is not lost): download-preview, size check, counts-only report.
