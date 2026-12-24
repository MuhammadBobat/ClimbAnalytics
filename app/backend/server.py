"""Local web service for the ClimbAnalytics app (CONTRACT.md section 8, version 0.1).

Run:  ~/venvs/climbanalytics-app/bin/python -m app.backend.server   (from the repo root; http://127.0.0.1:8765)
Serves app/frontend/ at / and the API under /api. One job at a time (jobs.py). Local only: binds to 127.0.0.1.
"""
from __future__ import annotations

import csv
import re
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import overlay, paths, run_clip
from .jobs import JobQueue
from .store import CLIP_ID, OUTCOMES, ROUTE_ID, SEXES, Store

COMPARE_WARNING = "Camera position was not checked. Compare with care."
INT_COLUMNS = {"frame_idx", "climber_found", "n_person_boxes", "plateau"}
STR_COLUMNS = {"state", "state_raw", "state_unknown_reason"}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def err(status, code, message):
    return ApiError(status, code, message)


def _json_error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def create_app(data_dir: Path | None = None, run_fn=None, source_label: str = "upload", start_worker: bool = True) -> FastAPI:
    """`source_label` is written to clip.json 'source'; test fixtures pass "synthetic" (CONTRACT.md section 1)."""
    store = Store(data_dir or paths.data_dir())
    jobs = JobQueue(store, run_fn)
    jobs.recover()

    @asynccontextmanager
    async def lifespan(_app):
        if start_worker:
            jobs.start()
        yield
        jobs.stop()

    app = FastAPI(title="ClimbAnalytics local app", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store, app.state.jobs = store, jobs

    @app.exception_handler(ApiError)
    async def _api_error(_req: Request, e: ApiError):
        return _json_error(e.status, e.code, e.message)

    @app.exception_handler(RequestValidationError)
    async def _validation(_req: Request, e: RequestValidationError):
        return _json_error(400, "bad_request", "The request was not valid.")

    @app.exception_handler(StarletteHTTPException)
    async def _http(_req: Request, e: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(e.status_code, "error")
        return _json_error(e.status_code, code, str(e.detail))

    # ----------------------------------------------------------------------------- helpers
    def need_clip(cid: str) -> dict:
        clip = store.read_clip(cid) if CLIP_ID.match(cid) else None
        if clip is None:
            raise err(404, "not_found", "No such clip.")
        return clip

    def need_file(cid: str, name: str) -> Path:
        need_clip(cid)
        p = store.clip_dir(cid) / name
        if not p.exists():
            raise err(409, "not_ready", f"{name} does not exist (the clip is not done).")
        return p

    def route_view(r: dict) -> dict:
        return {"id": r["id"], "name": r["name"], "grade": r["grade"], "clip_ids": list(r["clip_ids"])}

    def need_route(rid: str) -> dict:
        r = next((x for x in store.routes() if x["id"] == rid), None) if ROUTE_ID.match(rid) else None
        if r is None:
            raise err(404, "not_found", "No such route.")
        return r

    # ----------------------------------------------------------------------------- settings
    @app.get("/api/settings")
    def get_settings():
        return store.get_settings()

    @app.put("/api/settings")
    async def put_settings(request: Request):
        body = await _body(request)
        if "sex" not in body or body["sex"] not in (*SEXES, None):
            raise err(400, "bad_request", "sex must be 'male', 'female' or null.")
        return store.set_sex(body["sex"])

    # ----------------------------------------------------------------------------- clips
    @app.post("/api/clips", status_code=202)
    def upload(file: UploadFile = File(...)):
        sex = store.get_settings()["sex"]
        if sex not in SEXES:
            raise err(409, "sex_required", "Set sex in Settings before uploading a clip.")
        cid = store.new_id()
        d = store.clip_dir(cid)
        d.mkdir(parents=True)
        (d / "work").mkdir()
        (d / "exports").mkdir()
        name = Path(file.filename or "clip").name or "clip"
        ext = re.sub(r"[^a-z0-9]", "", Path(name).suffix.lower())[:6]
        t0 = time.time()
        with open(d / f"original.{ext or 'bin'}", "wb") as out:
            shutil.copyfileobj(file.file, out, 1024 * 1024)
        clip = run_clip.new_record(cid, name, source_label)
        clip["settings_used"] = {"sex": sex}
        clip["stages"][0]["seconds"] = round(time.time() - t0, 2)
        store.write_clip(cid, clip)
        jobs.enqueue(cid)
        return {"id": cid}

    @app.get("/api/clips")
    def list_clips():
        out = []
        for cid in store.list_ids():
            clip = store.read_clip(cid)
            checks = store.read_optional(cid, "checks.json") or []
            out.append({
                "id": cid, "original_filename": clip["original_filename"], "created_at": clip["created_at"],
                "state": clip["state"], "stage": clip["stage"], "progress": clip["progress"],
                "duration_s": (clip.get("video") or {}).get("duration_s"), "route_id": clip["attempt"]["route_id"],
                "outcome": clip["attempt"]["outcome"], "warnings_count": sum(1 for c in checks if c["result"] == "warn"),
                "thumb_url": f"/api/clips/{cid}/thumb" if (store.clip_dir(cid) / "thumb.jpg").exists() else None})
        out.sort(key=lambda c: c["created_at"], reverse=True)
        return out

    @app.get("/api/clips/{cid}")
    def get_clip(cid: str):
        clip = need_clip(cid)
        measures = store.read_optional(cid, "measures.json")
        return {"clip": clip, "checks": store.read_optional(cid, "checks.json") or [],
                "measures": measures["measures"] if measures and clip["state"] == "done" else None}

    @app.get("/api/clips/{cid}/frames")
    def get_frames(cid: str, format: str | None = None):
        p = need_file(cid, "frames.csv")
        if format == "csv":
            return FileResponse(p, media_type="text/csv")
        if format not in (None, "json"):
            raise err(400, "bad_request", "format must be 'csv' or omitted.")
        clip = store.read_clip(cid)
        with open(p, newline="") as f:
            reader = csv.reader(f)
            header = next(reader)
            cols = {h: [] for h in header}
            for row in reader:
                for h, v in zip(header, row):
                    cols[h].append(_cell(h, v))
        return {"fps": clip["video"]["fps"], "n_frames": len(cols["frame_idx"]), "columns": cols}

    @app.get("/api/clips/{cid}/video")
    def get_video(cid: str):
        return FileResponse(need_file(cid, "play.mp4"), media_type="video/mp4")

    @app.get("/api/clips/{cid}/thumb")
    def get_thumb(cid: str):
        return FileResponse(need_file(cid, "thumb.jpg"), media_type="image/jpeg")

    @app.post("/api/clips/{cid}/retry", status_code=202)
    def retry(cid: str):
        clip = need_clip(cid)
        if clip["state"] != "failed":
            raise err(409, "not_failed", "Only a failed clip can be run again.")
        sex = (clip.get("settings_used") or {}).get("sex") or store.get_settings()["sex"]
        if sex not in SEXES:
            raise err(409, "sex_required", "Set sex in Settings before running a clip.")
        clip["settings_used"] = {**(clip.get("settings_used") or {}), "sex": sex}
        run_clip.reset_for_run(clip)
        store.write_clip(cid, clip)
        jobs.enqueue(cid)
        return {"id": cid}

    @app.patch("/api/clips/{cid}")
    async def patch_clip(cid: str, request: Request):
        need_clip(cid)
        body = await _body(request)
        fields = {}
        if "route_id" in body:
            rid = body["route_id"]
            if rid is not None:
                if not isinstance(rid, str):
                    raise err(400, "bad_request", "route_id must be a string or null.")
                need_route(rid)
            fields["route_id"] = rid
        if "outcome" in body:
            if body["outcome"] not in OUTCOMES:
                raise err(400, "bad_request", "outcome must be null, 'topped', 'not_topped' or 'not_sure'.")
            fields["outcome"] = body["outcome"]
        if "note" in body:
            if not isinstance(body["note"], str) or len(body["note"]) > 2000:
                raise err(400, "bad_request", "note must be text of at most 2000 characters.")
            fields["note"] = body["note"]
        if not fields:
            raise err(400, "bad_request", "Nothing to change: give route_id, outcome or note.")
        return store.set_attempt(cid, fields)

    @app.delete("/api/clips/{cid}", status_code=204)
    def delete_clip(cid: str):
        need_clip(cid)
        if jobs.is_active(cid):
            raise err(409, "job_running", "This clip is being processed. Delete it when it has finished.")
        jobs.remove_queued(cid)
        store.delete_clip(cid)

    @app.delete("/api/clips", status_code=204)
    def delete_all(confirm: str | None = None):
        if confirm != "delete-all":
            raise err(400, "confirm_required", "Add ?confirm=delete-all to delete every clip and route.")
        if jobs.busy():
            raise err(409, "job_running", "A clip is being processed. Delete everything when it has finished.")
        for cid in list(jobs.queue):
            jobs.remove_queued(cid)
        store.delete_all()

    # ----------------------------------------------------------------------------- routes
    @app.get("/api/routes")
    def list_routes():
        return [route_view(r) for r in store.routes()]

    @app.post("/api/routes", status_code=201)
    async def create_route(request: Request):
        body = await _body(request)
        name, grade = _route_fields(body, require_name=True)
        with store.lock:
            r = {"id": "r_" + uuid.uuid4().hex[:8], "name": name, "grade": grade.get("grade"), "clip_ids": []}
            store.save_routes(store.routes() + [r])
        return route_view(r)

    @app.patch("/api/routes/{rid}")
    async def patch_route(rid: str, request: Request):
        need_route(rid)
        body = await _body(request)
        name, grade = _route_fields(body, require_name=False)
        with store.lock:
            routes = store.routes()
            r = next(x for x in routes if x["id"] == rid)
            if name is not None:
                r["name"] = name
            if "grade" in grade:
                r["grade"] = grade["grade"]
            store.save_routes(routes)
        return route_view(r)

    @app.delete("/api/routes/{rid}", status_code=204)
    def delete_route(rid: str):
        need_route(rid)
        store.delete_route(rid)

    @app.get("/api/routes/{rid}/compare")
    def compare(rid: str, clips: str = ""):
        route = need_route(rid)
        ids = [c for c in clips.split(",") if c]
        if len(ids) < 1:
            raise err(400, "bad_request", "Give clips=<id>,<id>.")
        out = []
        for cid in ids:
            clip = need_clip(cid)
            m = store.read_optional(cid, "measures.json")
            if clip["state"] != "done" or m is None:
                raise err(409, "not_ready", f"Clip {cid} has no measures yet.")
            out.append({"id": cid, "label": clip["original_filename"], "outcome": clip["attempt"]["outcome"],
                        "measures": [{k: x.get(k) for k in ("id", "label", "value", "unit", "status")} for x in m["measures"]]})
        return {"warning": COMPARE_WARNING, "clips": out}

    # ----------------------------------------------------------------------------- catalogue
    @app.get("/api/catalogue")
    def catalogue():
        return paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")

    # ----------------------------------------------------------------------------- storage and exports
    @app.get("/api/storage")
    def storage():
        return store.storage()

    @app.get("/api/clips/{cid}/export/csv")
    def export_csv(cid: str):
        clip = need_clip(cid)
        stem = Path(clip["original_filename"]).stem or cid
        return FileResponse(need_file(cid, "frames.csv"), media_type="text/csv", filename=f"{stem}_frames.csv")

    @app.get("/api/clips/{cid}/export/overlay")
    def export_overlay(cid: str):
        clip = need_clip(cid)
        need_file(cid, "frames.csv")
        need_file(cid, "play.mp4")
        try:
            out = overlay.make_overlay(store.clip_dir(cid), clip["video"]["width"], clip["video"]["height"])
        except RuntimeError as e:
            raise err(500, "overlay_failed", str(e))
        stem = Path(clip["original_filename"]).stem or cid
        return FileResponse(out, media_type="video/mp4", filename=f"{stem}_overlay.mp4")

    @app.get("/api/clips/{cid}/export/pdf")
    def export_pdf(cid: str):
        need_clip(cid)
        raise err(501, "not_implemented", "The PDF export is not built yet.")

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def unknown(rest: str):
        raise err(404, "not_found", "No such endpoint.")

    if paths.FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=paths.FRONTEND_DIR, html=True), name="frontend")
    return app


# --------------------------------------------------------------------------------------------- small helpers

async def _body(request: Request) -> dict:
    try:
        body = await request.json()
    except Exception:    # noqa: BLE001
        raise err(400, "bad_request", "The body must be JSON.")
    if not isinstance(body, dict):
        raise err(400, "bad_request", "The body must be a JSON object.")
    return body


def _route_fields(body: dict, require_name: bool):
    name = body.get("name")
    if name is None and not require_name:
        pass
    elif not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise err(400, "bad_request", "name must be text of 1 to 100 characters.")
    else:
        name = name.strip()
    grade = {}
    if "grade" in body:
        g = body["grade"]
        if g is not None and (not isinstance(g, int) or isinstance(g, bool) or not 0 <= g <= 15):
            raise err(400, "bad_request", "grade must be a whole number from 0 to 15, or null.")
        grade["grade"] = g
    return name, grade


def _cell(col: str, v: str):
    if v == "":
        return None
    if col in STR_COLUMNS:
        return v
    if col in INT_COLUMNS or col.endswith("_tier"):
        return int(v)
    return float(v)


app = None


def get_app() -> FastAPI:
    global app
    if app is None:
        app = create_app()
    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(get_app(), host="127.0.0.1", port=8765, log_level="info")
