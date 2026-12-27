"""Cancelling a running clip (CONTRACT.md 0.1.3, POST /clips/{id}/cancel). Not a pipeline change: it only stops subprocesses.

Every subprocess a job starts (ffprobe, ffmpeg, the pose script, the two helpers) goes through popen()/run() here, in its
own process group, and its pid is written to <clip>/work/pids.txt. cancel(clip_dir) sets the clip's flag and stops every
live group (SIGTERM, then SIGKILL after a grace period). process_clip calls check() between stages; a set flag raises
Cancelled. After a server crash, kill_strays(clip_dir) stops any group still alive whose command line names the clip folder.
"""
from __future__ import annotations

import os
import signal
import subprocess
import threading
from pathlib import Path

GRACE_S = 3.0
_tls = threading.local()
_lock = threading.Lock()
_controls: dict[str, "Control"] = {}


class Cancelled(Exception):
    pass


class Control:
    def __init__(self, clip_dir: Path):
        self.dir = Path(clip_dir)
        self.event = threading.Event()
        self.procs: set[subprocess.Popen] = set()
        self.lock = threading.Lock()


def _key(clip_dir) -> str:
    return str(Path(clip_dir).resolve())


def begin(clip_dir) -> Control:
    """Called by process_clip in the worker thread. A flag set before begin() (cancel while starting) is kept."""
    with _lock:
        ctl = _controls.setdefault(_key(clip_dir), Control(clip_dir))
    _tls.ctl = ctl
    return ctl


def end(clip_dir) -> None:
    with _lock:
        _controls.pop(_key(clip_dir), None)
    _tls.ctl = None


def current() -> Control | None:
    return getattr(_tls, "ctl", None)


def is_cancelled() -> bool:
    ctl = current()
    return bool(ctl and ctl.event.is_set())


def check() -> None:
    if is_cancelled():
        raise Cancelled()


def _stop_group(p: subprocess.Popen) -> None:
    for sig, wait in ((signal.SIGTERM, GRACE_S), (signal.SIGKILL, 1.0)):
        if p.poll() is not None:
            return
        try:
            os.killpg(p.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        try:
            p.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            pass


def stop_all() -> None:
    """Server shut-down (overnight phase 9): stop every live subprocess group of every running job, without the cancel
    flag, so the clip is not deleted. The job then records the interrupted message (a signal exit is not a pose failure),
    or, if the server exits first, recover() does at the next start."""
    with _lock:
        procs = [p for ctl in _controls.values() for p in list(ctl.procs)]
    for p in procs:
        _stop_group(p)


def popen(cmd, **kw) -> subprocess.Popen:
    ctl = current()
    p = subprocess.Popen(cmd, start_new_session=True, **kw)
    if ctl is not None:
        with ctl.lock:
            ctl.procs.add(p)
        try:
            work = ctl.dir / "work"
            if work.is_dir():
                with open(work / "pids.txt", "a") as f:
                    f.write(f"{p.pid}\n")
        except OSError:
            pass
        if ctl.event.is_set():
            _stop_group(p)
    return p


def forget(p: subprocess.Popen) -> None:
    ctl = current()
    if ctl is not None:
        with ctl.lock:
            ctl.procs.discard(p)


def run(cmd, **kw) -> subprocess.CompletedProcess:
    """subprocess.run(capture_output=True, text=True) through popen(), so a cancel can stop it."""
    p = popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)
    try:
        out, err = p.communicate()
    finally:
        forget(p)
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def cancel(clip_dir, create: bool = False) -> bool:
    """Set the flag of a running clip and stop its subprocesses. False if no job is running for that folder, unless
    create=True: then the flag is set in advance, for a job that has been taken off the queue but has not begun yet
    (begin() keeps it). The folder is deleted after a cancel, so a pre-set flag is never met by a later run."""
    with _lock:
        ctl = _controls.get(_key(clip_dir))
        if ctl is None and create:
            ctl = _controls[_key(clip_dir)] = Control(clip_dir)
    if ctl is None:
        return False
    ctl.event.set()
    with ctl.lock:
        procs = list(ctl.procs)
    for p in procs:
        threading.Thread(target=_stop_group, args=(p,), daemon=True).start()
    return True


def kill_strays(clip_dir) -> int:
    """After a restart: stop process groups listed in work/pids.txt that are still alive and whose command line names
    this clip folder (so a reused pid of another program is never touched). Returns how many were signalled."""
    clip_dir = Path(clip_dir)
    pids_file = clip_dir / "work" / "pids.txt"
    if not pids_file.exists():
        return 0
    n = 0
    for line in pids_file.read_text().split():
        try:
            pid = int(line)
        except ValueError:
            continue
        r = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
        if r.returncode != 0 or str(clip_dir.resolve()) not in r.stdout and str(clip_dir) not in r.stdout:
            continue
        try:
            os.killpg(pid, signal.SIGKILL)
            n += 1
        except (ProcessLookupError, PermissionError):
            pass
    pids_file.unlink(missing_ok=True)
    return n
