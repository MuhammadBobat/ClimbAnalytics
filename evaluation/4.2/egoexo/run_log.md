# Ego-Exo4D pilot step 1: run log (D-037, proposed)

No dataset content is recorded here: only job ids, versions, field and option names, counts and sizes.

## Phase A: environment (2026-12-21)

- Connection: the first attempt (earlier the same day) found no open SSH control socket and the host name did not resolve from the laptop, so nothing ran. The author reopened the connection; `ssh -O check csf3` then reported a running master. No authentication was attempted by the assistant.
- Partitions (`sinfo`, 2026-12-21): `serial` 1 core, 7-day maximum, used for the job; `multicore`, `multicore_small`, `interactive`, `himem`, GPU partitions also listed, not used.
- Working folder: `~/scratch/egoexo_pilot` on the CSF, mode 700, with `logs/`. Job names prefixed `egoexo_`.
- Job `26735835` (`egoexo_env`, partition `serial`, script `jobs/egoexo_env.sh`): COMPLETED, exit 0, 3 min 47 s.
- Environment: conda env `egoexo` in the home folder (`~/.conda/envs/egoexo`), Python 3.11 (choice of the assistant; the only Python constraint checked was that `pip` found `ego4d>=1.7.1`).
- Versions recorded: ego4d 1.7.3, awscli 1.46.3, boto3 1.45.5, botocore 1.45.5, Python 3.11.18, pip 26.3.1. `pip check`: no broken requirements.
- `egoexo --help` checked against the plan: the options `-o/--out_dir`, `--parts`, `--uids`, `--views`, `--splits`, `-u/--universities`, `--benchmarks`, `-y/--yes`, `-d/--delete`, `--force`, `--s3_profile` all exist. The listed parts include `metadata`, `annotations`, `downscaled_takes/448`, `expert_commentary`. Without `--parts` the default is `{metadata, captures, takes, trajectory, annotations}`, so `--parts` is always passed. Benchmarks listed include `proficiency`, `proficiency_demonstration`, `proficiency_demonstrator`.
- Not touched: `~/.aws`, environment variables, the author's other project.

Stopped here for the author to configure the `egoexo` S3 profile.

## Failed and abandoned attempts (2026-12-21 to 2026-12-23)

- Job `26736151` (`egoexo_preview1`, AWS route, `echo n | egoexo ... --s3_profile egoexo`): the job state was COMPLETED (4 s) because the script's last command succeeded, but the log ends `botocore.exceptions.ProfileNotFound: The config profile (egoexo) could not be found`, `exit: 1`. Nothing previewed, `data/` empty. The author never created the profile. **The AWS route is dropped (author, 2026-12-23).** Its script was deleted from the repo; this entry is the record.
- Route change: the author installed `lab22` 0.1.7 on the laptop (pip, venv; not used for any download) and put a Lab22 API key in `~/.lab22-key` on the CSF (mode 600, 56 bytes, prefix `l22_sk_` checked by the author; the assistant never read it). **Correction (2026-12-23, author):** the key is in `~/.lab22-key` on the laptop, not on the CSF; the terminal paste showing that file was from the CSF, so a copy may exist there (not checked).
- Jobs `26786403`, `26786423` and `26814856` (`egoexo_lab22_install`, `serial`): all FAILED, exit 127 (`lab22: command not found`) after `pip` reported `Errno 101 Network is unreachable` reaching pypi.org (jobs 26786403 and 26786423 checked in the log; 26814856 showed the same exit code and time, its log not read). `lab22` was not installed on the CSF. The third job was submitted before the author's message arrived; it had already ended when checked.
- **Cause (author's statement, 2026-12-23):** the CSF has blocked all outbound connections until at least 2027-01-04 (HPC notice of 2026-12-22, not in the repo). The first environment job (26735835, 2026-12-21) had network, which is consistent.
- **Paused, as instructed:** no retry, no ticket, no proxy or tunnel. No CSF job is running. Step 1 is rewritten for `lab22` in `PLAN_step1_lab22.md` with unsubmitted scripts in `jobs/` (`egoexo_lab22_describe_preview.sh`, `egoexo_lab22_download.sh`, `egoexo_lab22_video_size_preview.sh`). None was run or tested.

## Step 1b: schema of the files on the laptop (2026-12-23)

- Laptop rule changed by the author (D-037). Data in `~/lab22-data/egoexo4d` (9 JSON files, 47 MB; the `proficiency_demonstrator` files exist for train and val only, no test file). Read in place with `python3 -I evaluation/4.2/egoexo/schema_step1b.py ~/lab22-data/egoexo4d`; output saved as `schema_step1b_output.txt` (schema, counts and category values only; identifier-like keys and values are masked in the script).
- Script fix during the run: the first version treated any key longer than 30 characters as an identifier, which hid the per-take field names (the field `trimmed_trajectory_relative_path` is a fixed name, one per take). Corrected to mask only UUID-like or long hex keys, then re-run. No identifier was printed in either run.
- Nothing was run on the CSF.

## Step 2 and step 3 (2026-12-23, laptop, counts only)

- `counts_step2.py` (family rule in its docstring) wrote `counts_task_name_families.csv`, `counts_family_summary.csv`, `counts_family_labels.csv`, `counts_family_exo_cameras.csv`, `counts_family_settings.csv`, `counts_labelled_climbers.csv` and `counts_checks.csv`, each starting with comment lines (script, git commit `3e55a39`, release v2, SHA-256 of the five input files, date). No identifier appears in any CSV (checked for UUID patterns: none).
- Two issues found and fixed during the run: (1) a loop variable overwrote the check for takes without a participant id (printed 13, correct 0); (2) climber counts first included 61 label records that have no matching take, now counted separately in `counts_checks.csv`.
- Unexplained findings kept as counts: the Rock Climbing take counts differ from the paper's (1,215 against 1,251 and 186 against 210); 61 label records have no matching Rock Climbing take (60 absent from `takes.json`); 190 Uniandes takes list 5 non-ego cameras in the capture but 4 in `frame_aligned_videos`; one matched record sits in a different split in `splits.json` than the file it is in.
- Step 3: `check_takes_step3.py` wrote a two-line private file (mode 600, outside the repo; 74 bytes) with candidates (a) 721 and (b) 183 before the rule picked the first of each. Printed only: 2 lines, the two family names, label of take (a). `lab22` was not run and no video was opened.

## Correction: per-label climber counts (2026-12-23)

- **Wrong figure, corrected:** the first run of `counts_step2.py` counted climbers per label over all 782 label records, including the 61 that have no matching take: Novice 6, Early Expert 9, Intermediate Expert 12, Late Expert 9, total 36 distinct climbers. That figure was reported once in chat and written to `counts_labelled_climbers.csv`; the CSV was overwritten in the same session (before any commit) and the chat figure is superseded.
- **Cause:** my error. The script was changed to use matched records only (721), but I read the earlier run's final line, because the later output was cut by `head`. The per-file counts (train 6 + 5 + 8 + 4 = 23, val 0 + 3 + 3 + 2 = 8) were from matched records throughout. Arithmetic: 36 = 31 climbers with matched takes + 5 climbers who have only unmatched label records (the per-label differences 0 + 1 + 1 + 3 = 5 are those same 5 climbers).
- **Recomputed** (matched records, 721, train and val together): Novice 6, Early Expert 8, Intermediate Expert 11, Late Expert 6, total 31; no climber is in both files and none has more than one label, so the per-file counts sum to the combined counts (23 + 8 = 31). The script now writes per-file, sum and combined side by side, plus takes per label and takes per climber (min / median / max) to `counts_labelled_climbers.csv`.
