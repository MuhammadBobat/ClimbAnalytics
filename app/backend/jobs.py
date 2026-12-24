"""Job queue: one clip at a time, in a background thread (CONTRACT.md section 8).

Jobs survive a closed browser. After a restart a clip left 'running' is set to 'failed' with "Interrupted. Retry.";
clips left 'queued' are queued again. The run function is process_clip unless a test passes another.
"""
from __future__ import annotations

import threading
from collections import deque

from . import run_clip
from .store import Store

INTERRUPTED = "Interrupted. Retry."


class JobQueue:
    def __init__(self, store: Store, run_fn=None):
        self.store, self.run_fn = store, run_fn or run_clip.process_clip
        self.queue: deque[str] = deque()
        self.current: str | None = None
        self.cv = threading.Condition()
        self._stop = False
        self._thread: threading.Thread | None = None

    def recover(self) -> None:
        """Call once at start-up, before the worker starts."""
        for cid in self.store.list_ids():
            clip = self.store.read_clip(cid)
            if clip["state"] == "running":
                stage = clip.get("stage") or "pose"
                for s in clip["stages"]:
                    if s["id"] == stage:
                        s["status"] = "failed"
                clip.update(state="failed", stage=stage, failure={"stage": stage, "message": INTERRUPTED})
                self.store.write_clip(cid, clip)
            elif clip["state"] == "queued":
                self.queue.append(cid)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="job-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        with self.cv:
            self._stop = True
            self.cv.notify_all()

    def enqueue(self, cid: str) -> None:
        with self.cv:
            self.queue.append(cid)
            self.cv.notify_all()

    def remove_queued(self, cid: str) -> None:
        with self.cv:
            if cid in self.queue:
                self.queue.remove(cid)

    def is_active(self, cid: str) -> bool:
        return self.current == cid

    def busy(self) -> bool:
        return self.current is not None

    def _loop(self) -> None:
        while True:
            with self.cv:
                while not self.queue and not self._stop:
                    self.cv.wait()
                if self._stop:
                    return
                cid = self.queue.popleft()
                if not self.store.exists(cid):
                    continue
                self.current = cid
            try:
                self._run(cid)
            finally:
                with self.cv:
                    self.current = None
                    self.cv.notify_all()

    def _run(self, cid: str) -> None:
        clip = self.store.read_clip(cid)
        original = self.store.original(cid)
        try:
            self.run_fn(original, self.store.clip_dir(cid), clip["settings_used"]["sex"], clip_id=cid,
                        original_filename=clip["original_filename"], source=clip["source"])
        except Exception as exc:    # noqa: BLE001  (process_clip does not raise for clip problems; this is a bug guard)
            clip = self.store.read_clip(cid) or clip
            if clip["state"] != "failed":
                stage = clip.get("stage") or "uploaded"
                clip.update(state="failed", failure={"stage": stage, "message": f"Unexpected error: {type(exc).__name__}."})
                self.store.write_clip(cid, clip)
