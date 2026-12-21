# env_numpy_fix: NumPy 2.2.6 / Python 3.14 temporary-elision fault and the re-run comparison (2026-12-21)

Written for the dissertation record. Decision: `DECISIONS.md` D-038 (proposed). Notes: `docs/DISSERTATION_NOTES.md` item 27, gaps row 79.

| file | what it is |
|---|---|
| `tests/test_numpy_temporary_elision.py` | the minimal failing example (plain NumPy, no data, no repo code); fails on NumPy 2.2.6 + Python 3.14.7, passes on NumPy 2.3.2 and on Python 3.13 |
| `old_environment_freeze.txt` | `pip freeze` of the old shared environment, taken before any change; that environment is untouched |
| `requirements.lock.txt` | exact versions of the new environment (venv `~/venvs/climbanalytics-np232`, outside the repo); only NumPy differs from the old one |
| `scan_elision_patterns.py`, `scan_elision_sites.csv`, `scan_summary.md` | static scan for the failing pattern in the tracked project code (a superset: 1,137 candidate sites; it cannot tell arrays from scalars, so the re-runs are the evidence) |
| `items.json`, `rerun.py` | what was re-run, and the runner (two throwaway `git worktree` checkouts of the pushed HEAD, one per environment, same inputs) |
| `compare_runs.py`, `rerun_comparison.md`, `rerun_comparison.csv` | committed results vs old-environment re-run vs new-environment re-run, every file |
| `rescore_0.5.4a/` | the three saved detector checkpoints re-scored on the 5 own test photos (CPU) in each environment |
| `probes/` | the three small scripts that located the one numerical difference, with their outputs from three interpreters (`results.txt`) |

Method in one paragraph: the same current scripts were run on the same inputs in the old environment (Python 3.14.7, NumPy 2.2.6) and the new one (Python 3.14.7, NumPy 2.3.2), writing to separate worktrees, so the committed tree was never overwritten. "old = new" isolates the NumPy change; "committed = old" shows whether a committed result can be reproduced at all. Differences are reported as found; none was judged "close enough".
