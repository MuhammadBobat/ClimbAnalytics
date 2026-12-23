# Ego-Exo4D pilot step 1, lab22 route (D-037, proposed). NOT RUN. Paused.

Rewritten 2026-12-23. Replaces the AWS-profile / `egoexo` tool route, which is dropped (see `run_log.md`).
Do not run any step before the CSF's outbound block ends (author: HPC notice of 2026-12-22, blocked until at least 2027-01-04; the notice is not in the repo). No retry, no ticket, no proxy or tunnel.

## Rules (unchanged from the task, adapted)
- CSF only, through the author's open SSH connection; never authenticate; if the connection drops, stop. `sbatch` jobs only, never the login node. Check partitions and limits first. The author's other project is never touched. Work only under `~/scratch/egoexo_pilot` (mode 700); job names start `egoexo_`.
- The Lab22 key is in `~/.lab22-key` (mode 600, written by the author). Jobs load it with `export LAB22_API_KEY="$(cat ~/.lab22-key)"`. It is never read, printed or copied by the assistant; no `set -x`, no environment printing; `~/.aws` is not used.
- Nothing from the dataset reaches the laptop, the repo or the chat: no file contents, rows, take uids, participant ids or commentary text. Scripts on the CSF print only field names, file names, counts and sizes.
- Always `--parts` with named parts. Never `--parts default` or `all`, never `--delete`, `--force` or `--refresh-manifest`, no video part downloaded.
- Do not choose takes or define any rule at this step.

## Phase A (only after the block ends)
1. Check `sinfo`, then submit `jobs/egoexo_lab22_install.sh` (pip install `lab22` into the existing `egoexo` env; Python 3.11 satisfies the guide's 3.9+). Record the version (laptop trial: 0.1.7) and `lab22 download --help`.
2. Check the options against this plan: `--parts`, `--uids`, `--views`, `--universities`, `--benchmarks`, `--splits`, `--dry-run`, `--json`, `-y`.

## Phase B
0. `jobs/egoexo_lab22_describe_preview.sh`: `lab22 datasets --json` (entitlement and licence status), `lab22 describe egoexo4d --json` (parts, filters, per-filter file counts), and the preview of step 1.
1. Preview: `lab22 download egoexo4d -o <data dir> --parts metadata annotations --dry-run --json`. Report file count and size. **Stop if far from about 10.55 GB** (author's figure). Units differ: the guide gives metadata 44 MB plus annotations 10.3 GB in binary units (1 GB = 1024^3 bytes), about 11.1 decimal GB; compare in one unit before judging.
2. Download: `jobs/egoexo_lab22_download.sh`, the same selection with `-y`, then `lab22 verify`. Exit codes: 0 done, 1 usage or local, 2 key, 3 no licence, 4 incomplete (the guide allows re-running a few times at most after 4; here: report it instead, per the no-retry instruction). If the job cannot reach the storage, report the error.
3. From the files (names and fields not assumed; discovery first prints only file names and field names), report counts only:
   - rock climbing takes and participants per university, and how bouldering is told apart;
   - which file and field hold the demonstrator proficiency label, for which splits;
   - per university and split: takes and unique participants per label, and participants with more than one label;
   - whether the metadata records highest grade, years of experience or height per participant (field names and coverage only);
   - exo cameras per bouldering take, and any field saying which view is best or how it is placed.
   The uid lists needed in step 4 are written to files on the CSF only.
   *Not yet written:* the counting and discovery script. It cannot be written before the file names are known.
4. Size previews only (`--dry-run`, no video): `jobs/egoexo_lab22_video_size_preview.sh`, `--parts downscaled_takes/448 --views exo --uids <list from a file>`, for (a) **all bouldering takes** and (b) **labelled bouldering takes only**, each in total and per university. Report file counts and sizes.
   *Untested:* `xargs` may split a long uid list into several calls; check the output before trusting the totals. The dry run saves a file list in the data folder (guide); one folder is used for all selections, as the guide advises.

## Then
Save counts as CSV under `evaluation/4.2/egoexo/` (no uids or ids), extend `run_log.md`, update `docs/DISSERTATION_NOTES.md`, show the diff, and stop. No video download, no take choice, no rule.

## Open items
- The Lab22 terms and Ego-Exo4D licence text are unread in the repo (gaps table). The licence limits in D-037 are the author's instruction.
- Whether the author's Lab22 licence for `egoexo4d` is approved: unknown until `lab22 datasets` runs.
- The guide lists 12 university filter values; the official tool listed 17 (it also had bristol, kaust, unict, cmu_africa, frl_track_1_public). Which are used for climbing is a step 3 finding.
