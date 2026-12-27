"""Files under app/data/ (CONTRACT.md section 2): settings, routes, clips. All writes are atomic."""
from __future__ import annotations

import re
import shutil
import threading
import uuid
from pathlib import Path

from . import paths

CLIP_ID = re.compile(r"^c_[0-9a-f]{8}$")
ROUTE_ID = re.compile(r"^r_[0-9a-f]{8}$")
OUTCOMES = (None, "topped", "not_topped", "not_sure")
SEXES = ("male", "female")


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "clips").mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()    # settings.json, routes.json and clip attempt edits
        if not (self.root / "settings.json").exists():
            paths.write_json_atomic(self.root / "settings.json", {"schema_version": "0.1", "sex": None})
        if not (self.root / "routes.json").exists():
            paths.write_json_atomic(self.root / "routes.json", [])

    # settings
    def get_settings(self) -> dict:
        return paths.load_json(self.root / "settings.json")

    def set_sex(self, sex) -> dict:
        with self.lock:
            s = self.get_settings()
            s["sex"] = sex
            paths.write_json_atomic(self.root / "settings.json", s)
            return s

    def set_flag(self, key: str, value: bool) -> dict:
        """A boolean display setting (job 3: show_observations). Absent means the default, so older settings files still work."""
        with self.lock:
            s = self.get_settings()
            s[key] = bool(value)
            paths.write_json_atomic(self.root / "settings.json", s)
            return s

    # clips
    def clip_dir(self, cid: str) -> Path:
        return self.root / "clips" / cid

    def new_id(self) -> str:
        while True:
            cid = "c_" + uuid.uuid4().hex[:8]
            if not self.clip_dir(cid).exists():
                return cid

    def exists(self, cid: str) -> bool:
        return bool(CLIP_ID.match(cid)) and (self.clip_dir(cid) / "clip.json").exists()

    def read_clip(self, cid: str) -> dict | None:
        return paths.load_json(self.clip_dir(cid) / "clip.json") if self.exists(cid) else None

    def write_clip(self, cid: str, clip: dict) -> None:
        paths.write_json_atomic(self.clip_dir(cid) / "clip.json", clip)

    def list_ids(self) -> list[str]:
        return sorted(p.name for p in (self.root / "clips").iterdir() if CLIP_ID.match(p.name) and (p / "clip.json").exists())

    def read_optional(self, cid: str, name: str):
        p = self.clip_dir(cid) / name
        return paths.load_json(p) if p.exists() else None

    def original(self, cid: str) -> Path | None:
        found = sorted(self.clip_dir(cid).glob("original.*"))
        return found[0] if found else None

    def delete_clip(self, cid: str) -> None:
        with self.lock:
            shutil.rmtree(self.clip_dir(cid), ignore_errors=True)
            routes = self.routes()
            for r in routes:
                r["clip_ids"] = [c for c in r["clip_ids"] if c != cid]
            self.save_routes(routes)

    def delete_all(self) -> None:
        with self.lock:
            shutil.rmtree(self.root / "clips", ignore_errors=True)
            (self.root / "clips").mkdir(parents=True, exist_ok=True)
            paths.write_json_atomic(self.root / "routes.json", [])

    # routes
    def routes(self) -> list[dict]:
        return paths.load_json(self.root / "routes.json")

    def save_routes(self, routes: list[dict]) -> None:
        paths.write_json_atomic(self.root / "routes.json", routes)

    def set_attempt(self, cid: str, fields: dict) -> dict:
        """Apply route_id / outcome / note to a clip and keep routes.json clip_ids in step."""
        with self.lock:
            clip = self.read_clip(cid)
            clip["attempt"].update(fields)
            self.write_clip(cid, clip)
            if "route_id" in fields:
                routes = self.routes()
                for r in routes:
                    r["clip_ids"] = [c for c in r["clip_ids"] if c != cid]
                    if r["id"] == fields["route_id"]:
                        r["clip_ids"].append(cid)
                self.save_routes(routes)
            return clip

    def delete_route(self, rid: str) -> None:
        with self.lock:
            routes = self.routes()
            gone = next(r for r in routes if r["id"] == rid)
            for cid in gone["clip_ids"]:
                if self.exists(cid):
                    clip = self.read_clip(cid)
                    clip["attempt"]["route_id"] = None
                    self.write_clip(cid, clip)
            self.save_routes([r for r in routes if r["id"] != rid])

    # storage
    def storage(self) -> dict:
        used = videos = 0
        for p in self.root.rglob("*"):
            if p.is_file():
                size = p.stat().st_size
                used += size
                if p.name.startswith("original.") or p.suffix.lower() in (".mp4", ".mov", ".m4v", ".avi", ".mkv"):
                    videos += size
        return {"used_bytes": used, "videos_bytes": videos, "results_bytes": used - videos}
