# Second overnight report: app, 2026-12-25 to 26

Branch `app-overnight` (worktree `../ClimbAnalytics-app-overnight`). Machine for every figure here unless a line says otherwise: Apple M2, 8 cores, 8 GB RAM, macOS (Darwin 25.6.0). Decisions made without asking are drafted in `app/OVERNIGHT_DECISIONS_DRAFT.md` (OD-14 onwards), not in `DECISIONS.md`. References: only those in `app/REFERENCES_VERIFIED.md`; anything else is marked unverified.

## How I read the brief

- **"This worktree"**: the session opened in the main checkout (branch `main`). The brief says to work on branch `app-overnight`, which already has its own worktree, so all work is in `../ClimbAnalytics-app-overnight`. The main checkout was not changed (its untracked files are other work and were left alone).
- **The author's server on 8765 runs from this worktree's code.** Its working folder is `ClimbAnalytics-app-overnight`, and its data folder is `CLIMB_APP_DATA=ClimbAnalytics-app/app/data` (read from the process environment, nothing opened). Python modules load at start, so back-end changes reach it only after a restart, which I did not do. Front-end files and some config files are read from disk on each request (front end served with `Cache-Control: no-cache`), so **the author's browser sees front-end changes on reload**. I kept every commit in a working state. A second, stopped (state T) uvicorn on 8765 from 21:12 was also left alone.
- **"The author's real data folder"** (phase 7) = `ClimbAnalytics-app/app/data`, the folder the 8765 server uses. It is copied, never written.
- **Own clips** = `footage/test/IMG_2412, 2416, 2417, 2419, 2420.MOV` in the main checkout (read only; cuts and copies go in the session scratchpad).
- **Ports**: my servers use 8770 and up; the e2e suite uses its own 8797.
- **Branches**: no branch was created. The phase 0c dry run used a detached throwaway worktree (`git worktree add --detach`), removed after.

## Phase 0. Branches and merge clean-up

**a) Branches and worktrees (report only, 2026-12-25 00:30 UK).** "Merged" = the branch tip is an ancestor (`git merge-base --is-ancestor`, same answer as `git branch --merged`).

| Branch | Tip | Worktree | In app-build | In main |
|---|---|---|---|---|
| main | e919e78 | `ClimbAnalytics` (main checkout; untracked files of other work, untouched) | no | yes |
| app-build | f31e1c7 then dcb7202 (0b) | `ClimbAnalytics-app` (clean; holds the author's `app/data`, gitignored) | yes | no |
| app-backend | e29ae98 | `ClimbAnalytics-app-backend` (untracked `training/checkpoints`, `training/weights`, `validation/weights`) | yes | no |
| app-frontend | 71f8a0c | `ClimbAnalytics-app-frontend` (clean) | yes | no |
| app-overnight | dcb7202 at the start | `ClimbAnalytics-app-overnight` (this one) | yes after 0b | no |
| spike/blazepose-z | cdf40f2 | none | no | no |
| remote only: origin/classifier-4.1 | | none | not checked | not checked |

**b) Fast-forward.** The app-build worktree was clean and app-build (f31e1c7) was an ancestor of app-overnight (dcb7202, 12 commits ahead). Suites on dcb7202, before any change of this run: back end **34/34** (9.0 s), front end on the mock **32/32** (3 min 46 s), real end to end **5/5** (8 min 28 s; plugged in, 80%, load 2.96 at start). Then `git merge --ff-only app-overnight` in `ClimbAnalytics-app`: app-build is now **dcb7202**. Its `app/data` (gitignored) was not touched.

**c) Dry run for main.** Throwaway detached worktree from main (e919e78) in the session scratchpad; `git merge --no-commit --no-ff app-build`: **"Automatic merge went well", no conflicts.** 131 files added, 1 changed: `.gitignore` (the one file outside `app/`; it gains the app's ignore lines: `app/data/`, `app/tmp/`, `node_modules/`, video files under `app/`). Aborted, worktree removed and pruned. Main and its checkout were not touched.

**d) Could be removed, for the author to approve (nothing deleted):** branches `app-backend` and `app-frontend` (fully in app-build) and their worktrees `ClimbAnalytics-app-backend` and `ClimbAnalytics-app-frontend`. Note: the app-backend worktree holds untracked `training/checkpoints`, `training/weights` and `validation/weights`; check whether they are links or the only copy before removing it (`git worktree remove` refuses while untracked files are there, `--force` would delete them).

**Also done in phase 0:** `app/REFERENCES_VERIFIED.md` written as given. Earlier text corrected: `OVERNIGHT_REPORT.md` (WCAG, Machado, Kincaid, Nielsen and Wharton now point at the verified list; the tritanopia column of the colour table is withdrawn, since the verified reference does not cover tritan types) and `OVERNIGHT_DECISIONS_DRAFT.md` (OD-11 "all three types" now "protan and deutan"). `a11y/cvd_sim.py` no longer computes tritanopia; `readability.py` and `zoom_check.mjs` cite the verified list (1.4.10 is marked as outside its list of criteria).

