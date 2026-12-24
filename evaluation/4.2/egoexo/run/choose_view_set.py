"""Seeded random viewing set (D-061 item 14, post hoc QC; the author's request of 2026-12-24): 10 of the 33 trial takes, by LIST NUMBER, excluding the
four already watched (15, 16, 20, 22). Rule fixed here BEFORE the draw: rank every eligible list number n by sha256(f"{SEED}:view:{n}") (hex, ascending) and
take the first 10. No stratification (group is deliberately not read, so no group is looked at). Writes the numbers only, to a private file.
Usage: python3 -I choose_view_set.py <private run folder>"""
import hashlib, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

SEED = 20261225
N_TAKES, N_VIEW = 33, 10
EXCLUDED = (15, 16, 20, 22)


def draw():
    elig = [n for n in range(1, N_TAKES + 1) if n not in EXCLUDED]
    ranked = sorted(elig, key=lambda n: hashlib.sha256(f"{SEED}:view:{n}".encode()).hexdigest())
    return sorted(ranked[:N_VIEW])


if __name__ == "__main__":
    out = private.private_dir(sys.argv[1])
    nums = draw()
    private.write_private(out / "view_nums2.txt", " ".join(map(str, nums)) + "\n")
    print(f"drew {len(nums)} of {N_TAKES - len(EXCLUDED)} eligible list numbers (seed {SEED}); written to the private folder")
