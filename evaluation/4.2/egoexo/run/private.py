"""Guards for the Ego-Exo4D whole-take run (D-061). Helper, imported by the scripts in this folder.

Private files (take ids, climber ids, per-frame outputs, manifests) must never be written inside the repository or under
Desktop, Documents or Library (iCloud may sync them). Files are mode 600, folders mode 700.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# A traceback can quote an identifier; print only the error type instead.
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)

REPO = Path(__file__).resolve().parents[4]
HOME = Path.home()
FORBIDDEN = [REPO] + [HOME / x for x in ("Desktop", "Documents", "Library", "Library/Mobile Documents")]


def is_forbidden(p) -> bool:
    rp = Path(os.path.realpath(os.path.expanduser(str(p))))
    return any(rp == Path(os.path.realpath(f)) or Path(os.path.realpath(f)) in rp.parents for f in FORBIDDEN)


def require_private(p) -> Path:
    if is_forbidden(p):
        raise SystemExit("refusing: path is in the repository or under Desktop, Documents or Library")
    return Path(os.path.expanduser(str(p)))


def private_dir(p) -> Path:
    p = require_private(p)
    p.mkdir(parents=True, exist_ok=True)
    os.chmod(p, 0o700)
    return p


def write_private(path, text: str) -> Path:
    path = require_private(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(path, 0o600)
    return path
