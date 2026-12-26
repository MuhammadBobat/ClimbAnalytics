# Third overnight report: app, 2026-12-26 to 27

Branch `app-overnight`, worktree `../ClimbAnalytics-app-overnight` (equal to `app-build` at the start, 6e764b9). Machine for every figure here unless a line says otherwise: Apple M2, 8 cores, 8 GB RAM, macOS (Darwin 25.6.0), Chrome 159. Decisions made without asking are drafted in `app/OVERNIGHT_DECISIONS_DRAFT.md` (OD-24 onwards), not in `DECISIONS.md`. Decision IDs cited here were checked to exist in `DECISIONS.md`.

## How I read the brief

- **Documents the brief names but that are not in the repo:** `claude/PROJECT_PLAN.md` and `claude/FEEDBACK_RESEARCH.md` do not exist in any checkout (searched the five worktrees, the desktop and the documents folders). The only plan found is `~/Desktop/PROJECT_PLAN.md.pdf` (dated 2 Aug, phases 0 to 7, no step 3.6 and no step 5.4); I read it. **FEEDBACK_RESEARCH section 5 was not available**, so phase 5 follows the wording rules as the brief itself lists them (what was measured and over which time; estimates named as estimates; no grading, cause or advice; no depth, wall distance, grip or force; LDLJ and SPARC hidden; unreliable measures flagged or left out) plus D-010 and D-015.
- **Step 3.6 (climb window)** exists as `DECISIONS.md` D-058 (proposed; for Ego-Exo4D takes; cut-offs from four own clips and two takes, `evaluation/3.6_climb_window/`). The brief asks for margins from the own clips only, so phase 2 re-derives every number from the own clips with the same quantile conventions as `cutoffs.py`, and does not reuse `cutoffs.json` (which used take data). Only the code of that folder was read, never take data.
- **The author's server on 8765** (pid 84862, restarted by the author since job 2) runs from this worktree with `CLIMB_APP_DATA=ClimbAnalytics-app/app/data`. Front-end files are read from disk on each request, so the author's browser sees front-end changes on reload; Python changes need a restart, which I do not do. Every commit is kept in a working state.
- **Own clips:** `footage/test/IMG_2412, 2416, 2417, 2419, 2420.MOV` (main checkout, read only), uploaded through the app to a scratch server on port 8770 with `CLIMB_APP_DATA` in the session scratchpad; that data folder is deleted at the end. Sex set to male (D-005: the own footage is male).

## Phase 0. Baseline

Head `6e764b9` (app-overnight = app-build). Suites on it, Apple M2:
- back end **37/37** (10.5 s);
- front end on the mock **33/33** (4 min 23 s);
- end to end **5/5** (8 min 23 s). Note: the phase 1 front-end edits started while this run was on its third test; the run read front-end files from disk, so tests 3 to 5 may have seen partly edited files. The back-end and front-end runs above finished before any edit.

## Phase 1. "Little movement" renamed "Calmer moments" (label only)

**Done** (OD-24): lane **"Calmer moments"**, measure **"Time in calmer moments"** in the glossary (term and state), the catalogue (label, technical label, explanation, the time-shares group), `measure_labels.json`, the timeline lanes (`frames.js`), the mock, the PDF Figure 2 caption, the timeline data-table note and a new line under the review timeline. The one plain line, used wherever the state is explained: "Calmer moments are moments when your hips, hands and feet were all moving at or below this clip's own cut-off for fast movement. It does not mean you were still." The other three lane names are unchanged; their explanations now say "did not" instead of "moved little". The glossary's avoid list (little movement, fully still, immobile, immobility) is enforced by the existing wording lint. Internal keys, CSV columns and values are unchanged; no contract field changed, so the contract stays 0.3.0.

**Checked:**
- Back end 37/37: one test (`test_catalogue_endpoint`) pins the catalogue's technical label to `measure_labels.json`; the technical label was renamed too, so the pin holds. Front end 33/33. axe: **0 violations in 40 scans** (20 screens and states, light and dark).
- Driven in Chrome on the mock (1280 x 900, light and dark): review (lanes, measure row, "What is this?"), Method (Measures, Words used, Timeline names). The four lanes read: Calmer moments / Only hips moving / Only a hand or foot moving / Hips and a hand or foot moving / Could not judge. No console errors.
- PDF of IMG_2412 from the scratch server: `pdf_check.py` finds no layout problem (6 pages, 0 images); the Figure 2 caption carries the line; the summary reads "the largest share was 'Calmer moments' (75%)".
- End to end: run after the five own clips finish processing (one pose job at a time), see phase 2.
