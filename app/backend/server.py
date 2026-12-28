"""Local web service for the ClimbAnalytics app (CONTRACT.md section 8, version 0.1).

Run:  ~/venvs/climbanalytics-app/bin/python -m app.backend.server   (from the repo root; http://127.0.0.1:8765)
Serves app/frontend/ at / and the API under /api. One job at a time (jobs.py). Local only: binds to 127.0.0.1.
"""
from __future__ import annotations

import json

import csv
import re
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import cancel, clip_extras, comparison, corrections, headline, holds_route, intake, labelling, local_only, observations, offline, overlay, paths, pauses, pdf_report, run_clip, tips, version
from .jobs import JobQueue
from .store import CLIP_ID, OUTCOMES, ROUTE_ID, SEXES, Store

COMPARE_WARNING = "Camera position was not checked. Compare with care."
INT_COLUMNS = {"frame_idx", "climber_found", "n_person_boxes", "plateau"}
STR_COLUMNS = {"state", "state_raw", "state_unknown_reason"}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


class NoCacheStatic(StaticFiles):
    """Front-end files with Cache-Control: no-cache, so the browser checks for a newer file each time (it still reuses an
    unchanged one via ETag). Without it, a browser kept running old scripts after the app was updated."""
    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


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
        cancel.stop_all()          # Ctrl+C on start.sh: the pose process has its own session and would run on (phase 9)

    app = FastAPI(title="ClimbAnalytics local app", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.add_middleware(local_only.LocalOnly)      # job 9 (D-100): Host and Origin checks; no CORS headers are ever added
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

    @app.exception_handler(ValueError)       # json.JSONDecodeError and csv/number errors: a damaged file in the data folder
    async def _damaged(_req: Request, e: ValueError):
        return _json_error(500, "damaged_file", "A file this page needs could not be read; it may be damaged. If this is one "
                                                "clip, delete it and upload the video again. If it keeps happening, restore "
                                                f"app/data from a backup (app/backup.sh). ({type(e).__name__})")

    @app.exception_handler(Exception)
    async def _unexpected(_req: Request, e: Exception):
        return _json_error(500, "unexpected", f"The server hit an unexpected problem ({type(e).__name__}). Try again. If it "
                                              "happens again, stop the app with Ctrl+C and start it again with app/start.sh.")

    # ----------------------------------------------------------------------------- helpers
    def need_clip(cid: str) -> dict:
        clip = store.read_clip(cid) if CLIP_ID.match(cid) else None
        if clip is None:
            raise err(404, "not_found", "There is no clip with this address. It may have been deleted. Go back to Clips to see the clips you have.")
        return clip

    def need_file(cid: str, name: str) -> Path:
        need_clip(cid)
        p = store.clip_dir(cid) / name
        if not p.exists():
            if (store.read_clip(cid) or {}).get("state") == "done":
                raise err(409, "file_missing", f"This clip's file {name} is missing, so this cannot be made. It may have been "
                                               f"moved or deleted outside the app. Delete the clip and upload the video again.")
            raise err(409, "not_ready", f"The clip is not done yet ({name} does not exist). Wait until processing has finished.")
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
        # job 3 (0.4.0): show_observations, default on when absent. Job 7 (0.8.0): show_hold_results, the testing switch for
        # hold-based results (Moves tab, route and move corrections), default OFF when absent (D-087, D-097)
        flags = [k for k in ("show_observations", "show_hold_results") if k in body]
        for k in flags:
            if not isinstance(body[k], bool):
                raise err(400, "bad_request", f"{k} must be true or false.")
        out = None
        for k in flags:
            out = store.set_flag(k, body[k])
        if flags and "sex" not in body:
            return out
        if "sex" not in body or body["sex"] not in (*SEXES, None):
            raise err(400, "bad_request", "sex must be 'male', 'female' or null.")
        return store.set_sex(body["sex"])

    # ----------------------------------------------------------------------------- clips
    def save_limited(file: UploadFile, dest: Path) -> int:
        """Copy the upload to dest, stopping as soon as it passes the size limit (413 file_too_large, nothing kept)."""
        cap = intake.limits()["max_file_mb"] * intake.MB
        n = 0
        with open(dest, "wb") as out:
            while chunk := file.file.read(1024 * 1024):
                n += len(chunk)
                if n > cap:
                    break
                out.write(chunk)
        if n > cap:
            dest.unlink(missing_ok=True)
            size = file.size if file.size and file.size > n else None
            raise err(413, "file_too_large", intake.size_problem(size or n)["message"] if size else
                      f"This file is larger than {intake.fmt_mb(cap)}. The largest file the app takes is {intake.fmt_mb(cap)}. "
                      f"Trim the clip, or save it at a lower quality, then choose it again.")
        return n

    @app.get("/api/limits")
    def get_limits():
        lim = intake.limits()
        return {"max_file_bytes": lim["max_file_mb"] * intake.MB, "max_file_text": intake.fmt_mb(lim["max_file_mb"] * intake.MB),
                "max_duration_s": lim["max_duration_s"], "max_duration_text": intake.fmt_duration(lim["max_duration_s"]),
                "provisional": bool(lim.get("provisional"))}

    @app.post("/api/clips/probe")
    def probe(file: UploadFile = File(...)):
        """Facts, limit problems and the time estimate for a file, before it is uploaded for real. Nothing is kept."""
        tmp_dir = store.root / "tmp"
        tmp_dir.mkdir(exist_ok=True)
        tmp = tmp_dir / f"probe_{uuid.uuid4().hex[:8]}"
        name = Path(file.filename or "clip").name or "clip"
        try:
            try:
                n = save_limited(file, tmp)
            except ApiError as e:
                return {"filename": name, "size_bytes": file.size, "video": None, "problems": [{"code": e.code, "message": e.message}], "estimate": None}
            problems = [x for x in [intake.size_problem(n), intake.disk_problem(store.root, 3 * n) if n else None] if x]
            facts = intake.probe(tmp) if n else None
            if n and facts is None:
                problems.append({"code": "unreadable", "message": "This file could not be read as a video. Choose an MP4 or MOV video file."})
            if facts:
                dp = intake.duration_problem(facts["duration_s"])
                if dp:
                    problems.append(dp)
            est = intake.estimate(facts["n_frames"], facts["width"], facts["height"]) if facts and not problems else None
            return {"filename": name, "size_bytes": n, "video": facts, "problems": problems, "estimate": est}
        finally:
            tmp.unlink(missing_ok=True)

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
        dest = d / f"original.{ext or 'bin'}"
        try:
            n = save_limited(file, dest)
            lp = intake.disk_problem(store.root, 2 * n)          # the original is on disk; processing needs about twice more
            if lp:
                raise err(507, lp["code"], lp["message"])
            facts = intake.probe(dest)
            dp = intake.duration_problem(facts and facts["duration_s"])
            if dp:
                raise err(413, dp["code"], dp["message"])
        except ApiError:
            shutil.rmtree(d, ignore_errors=True)
            raise
        clip = run_clip.new_record(cid, name, source_label)
        clip["settings_used"] = {"sex": sex}
        clip["stages"][0]["seconds"] = round(time.time() - t0, 2)
        clip["estimate"] = intake.estimate(facts["n_frames"], facts["width"], facts["height"]) if facts else None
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
        ms = measures["measures"] if measures and clip["state"] == "done" else None
        # ui-tidy-1228 (D-098): `measures` stays the whole clip; `headline` is the one set the app shows (additive)
        return {"clip": clip, "checks": store.read_optional(cid, "checks.json") or [], "measures": ms,
                "headline": headline.for_clip(store.clip_dir(cid), clip, ms)}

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

    @app.post("/api/clips/{cid}/cancel")
    def cancel_clip(cid: str):
        """Stop a queued or running clip and delete it with every file (CONTRACT 0.1.3)."""
        clip = need_clip(cid)
        if clip["state"] not in ("queued", "running") and not jobs.is_active(cid):
            raise err(409, "not_running", "Only a queued or running clip can be cancelled. Delete it instead.")
        how = jobs.cancel(cid)
        if how == "stopping":
            stopped = jobs.wait_idle(cid, timeout=20.0)
            return JSONResponse({"id": cid, "cancelled": True, "deleted": stopped and not store.exists(cid)},
                                status_code=200 if stopped else 202)
        store.delete_clip(cid)
        return {"id": cid, "cancelled": True, "deleted": True}

    @app.delete("/api/clips/{cid}", status_code=204)
    def delete_clip(cid: str):
        need_clip(cid)
        if jobs.is_active(cid):
            raise err(409, "job_running", "This clip is being processed. Cancel it on its Processing page instead.")
        jobs.remove_queued(cid)
        store.delete_clip(cid)

    @app.delete("/api/clips", status_code=204)
    def delete_all(confirm: str | None = None):
        if confirm != "delete-all":
            raise err(400, "confirm_required", "Add ?confirm=delete-all to delete every clip and route.")
        if jobs.busy():
            raise err(409, "job_running", "A clip is being processed. Cancel it on its Processing page, or wait until it has finished, then delete everything.")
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
            hl = headline.for_clip(store.clip_dir(cid), clip, m["measures"])     # ui-tidy-1228 (D-098): the headline basis
            out.append({"id": cid, "label": clip["original_filename"], "outcome": clip["attempt"]["outcome"],
                        "measures": [{k: x.get(k) for k in ("id", "label", "value", "unit", "status", "basis")} for x in hl["measures"]],
                        **headline.summary(hl)})
        rec, caution = comparison.route_caution([need_clip(c) for c in dict.fromkeys(ids)])
        # job 9 (D-101): `recording`; finish-1228-merge (D-102, 0.11.0): one `caution` for the page, which ends with `warning`
        res = {"warning": COMPARE_WARNING, "clips": out, "recording": rec, "caution": caution}
        if len(ids) == 2 and ids[0] != ids[1]:          # job 3, phase 6 (contract 0.4.0): whole-attempt comparison sentences
            res["comparison"] = comparison.build(store.clip_dir(ids[0]), store.clip_dir(ids[1]))
        return res

    # ----------------------------------------------------------------------------- hold layer (0.2.0, exploratory, off)
    NO_HOLDS = "Holds and route were not found for this clip. The hold layer is switched off until its five settings are set."

    @app.get("/api/hold-layer")
    def hold_layer():
        return {"enabled": holds_route.enabled(), "exploratory": True, "unset_params": holds_route.unset_params(),
                "params": holds_route.params()}

    def need_hold_file(cid: str, name: str) -> Path:
        need_clip(cid)
        p = store.clip_dir(cid) / name
        if not p.exists():
            raise err(409, "not_available", NO_HOLDS)
        return p

    @app.get("/api/clips/{cid}/reference-frame")
    def reference_frame(cid: str):
        return FileResponse(need_hold_file(cid, "reference.jpg"), media_type="image/jpeg")

    @app.get("/api/clips/{cid}/holds")
    def get_holds(cid: str):
        return paths.load_json(need_hold_file(cid, "holds.json"))

    @app.get("/api/clips/{cid}/route")
    def get_route(cid: str):
        need_hold_file(cid, "route.json")
        return holds_route.read_route(store.clip_dir(cid))

    @app.put("/api/clips/{cid}/route/correction")
    async def put_route_correction(cid: str, request: Request):
        """The user's tap-to-correct: holds added to or removed from the found route, and optionally the start holds.
        Job 7 (0.8.0): stored as the `route` part of corrections.json, marked "corrected by you" (D-090, D-097)."""
        need_hold_file(cid, "route.json")
        body = await _body(request)
        holds = paths.load_json(need_hold_file(cid, "holds.json"))
        try:
            corr = holds_route.validate_correction(body, {h["id"] for h in holds["holds"]})
        except ValueError as e:
            raise err(400, "bad_request", str(e))
        corr["updated_at"] = run_clip.now_iso()
        corrections.save_part(store.clip_dir(cid), "route", corr)
        return holds_route.read_route(store.clip_dir(cid))

    @app.delete("/api/clips/{cid}/route/correction")
    def delete_route_correction(cid: str):
        need_hold_file(cid, "route.json")
        corrections.save_part(store.clip_dir(cid), "route", None)
        return holds_route.read_route(store.clip_dir(cid))

    @app.get("/api/clips/{cid}/contacts")
    def get_contacts(cid: str):
        need_hold_file(cid, "contacts.csv")
        return {"exploratory": True, "contacts": holds_route.read_contacts(store.clip_dir(cid))}

    # ----------------------------------------------------------------------------- job 3: read-only extras (exploratory)
    def need_done(cid: str) -> Path:
        clip = need_clip(cid)
        need_file(cid, "frames.csv")
        if clip["state"] != "done":
            raise err(409, "not_ready", "The clip is not done yet. Wait until processing has finished.")
        return store.clip_dir(cid)

    @app.get("/api/clips/{cid}/climb-window")
    def climb_window(cid: str):
        """Draft climb window from pose only (OD-25): START, END candidates A, B, C and the measures inside each window.
        Exploratory; whole-clip measures stay the headline."""
        d = need_done(cid)
        if not clip_extras.CW_CONFIG.exists():
            raise err(409, "not_available", "The climb window is not set up in this version.")
        return clip_extras.climb_window_view(d)

    @app.get("/api/clips/{cid}/observations")
    def get_observations(cid: str):
        """Written observations (OD-28, OD-31). Tips follow-up: both are switched off (OD-39, OD-41), so `sentences` is empty
        and `about` is null; `suspended` says why."""
        d = need_done(cid)
        need_file(cid, "measures.json")
        obs = observations.build(d)
        return {"exploratory": True, "show": store.get_settings().get("show_observations", True), **obs}

    @app.get("/api/clips/{cid}/hips-still-spans")
    def get_hips_still_spans(cid: str):
        """The spans in which the hips stayed still (the former pause list, OD-34), kept as data while the pause measure is
        being checked (tips follow-up, OD-41). Not shown on the review or in the PDF."""
        return pauses.hips_still_spans(need_done(cid))

    @app.get("/api/clips/{cid}/tips")
    def get_tips(cid: str):
        """Things to try (OD-30): rule-based cards, exploratory. `show` is the Settings switch (default on)."""
        d = need_done(cid)
        return {**tips.build(d, tips.others_for(d)), "show": store.get_settings().get("show_observations", True)}

    @app.get("/api/clips/{cid}/reliability")
    def reliability(cid: str):
        """Seconds and frames each body part was seen, filled across a gap, or not estimated (phase 4, OD-27). Counts only."""
        return clip_extras.reliability_view(need_done(cid))

    # ----------------------------------------------------------------------------- job 7 (0.8.0): Moves tab and corrections
    # Hold-based output stays behind the Settings switch show_hold_results (default off, "for testing"; D-087, D-097).
    # Corrections live in corrections.json, apart from the system output, and are never labels (D-090).
    def hold_switch() -> bool:
        return store.get_settings().get(corrections.HOLD_SWITCH, False) is True

    def corr(fn, *a):
        try:
            return fn(*a)
        except corrections.CorrectionError as e:
            raise err(e.status, e.code, e.message)

    def done_clip(cid: str) -> tuple[dict, Path]:
        d = need_done(cid)
        return store.read_clip(cid), d

    @app.get("/api/clips/{cid}/moves")
    def get_moves(cid: str):
        """The Moves tab: one move list in time order from moves.py (D-072, D-073). Hidden unless the switch is on."""
        clip, d = done_clip(cid)
        return corrections.moves_view(d, clip, hold_switch())

    @app.get("/api/clips/{cid}/corrections")
    def get_corrections(cid: str):
        clip, d = done_clip(cid)
        return corrections.view(d, clip, hold_switch())

    @app.put("/api/clips/{cid}/corrections/window")
    async def put_window(cid: str, request: Request):
        clip, d = done_clip(cid)
        w = corr(corrections.validate_window, await _body(request), float(clip["video"]["duration_s"]))
        corrections.save_part(d, "window", w)
        return corrections.view(d, clip, hold_switch())

    def need_hold_correction(cid: str) -> tuple[dict, Path]:
        clip, d = done_clip(cid)
        if not hold_switch():
            raise err(409, "hidden", corrections.SWITCH_OFF)
        if holds_route.read_contacts(d) is None:
            raise err(409, "not_available", corrections.NO_HOLDS)
        return clip, d

    @app.put("/api/clips/{cid}/corrections/route")
    async def put_route_part(cid: str, request: Request):
        clip, d = need_hold_correction(cid)
        holds = paths.load_json(need_hold_file(cid, "holds.json"))
        try:
            c = holds_route.validate_correction(await _body(request), {h["id"] for h in holds["holds"]})
        except ValueError as e:
            raise err(400, "bad_request", str(e))
        c["updated_at"] = run_clip.now_iso()
        corrections.save_part(d, "route", c)
        return corrections.view(d, clip, True)

    @app.put("/api/clips/{cid}/corrections/moves")
    async def put_moves(cid: str, request: Request):
        clip, d = need_hold_correction(cid)
        body = await _body(request)
        rows, hold_ids = corr(corrections.system_rows_for_validation, d, clip)
        edits = corr(corrections.validate_moves, body, rows, hold_ids, float(clip["video"]["duration_s"]))
        corrections.save_part(d, "moves", edits)
        return corrections.view(d, clip, True)

    @app.delete("/api/clips/{cid}/corrections/{part}")
    def delete_part(cid: str, part: str):
        """Undo one part: back to the app's own output for it (the system files were never changed)."""
        clip, d = done_clip(cid)
        if part not in corrections.PARTS:
            raise err(404, "not_found", "No such part. Use window, route or moves.")
        corrections.save_part(d, part, None)
        return corrections.view(d, clip, hold_switch())

    @app.delete("/api/clips/{cid}/corrections")
    def delete_corrections(cid: str):
        clip, d = done_clip(cid)
        corrections.clear_all(d)
        return corrections.view(d, clip, hold_switch())

    @app.get("/api/clips/{cid}/export/corrections")
    def export_corrections(cid: str):
        """The climber's corrections and the numbers recalculated from them, every value marked corrected by you. Carries
        kind "climber_correction" and not_a_label true, so the label scorer refuses it (D-090)."""
        clip, d = done_clip(cid)
        doc = corrections.load(d)
        if not corrections.is_corrected(doc):
            raise err(409, "not_available", "Nothing was corrected for this clip.")
        out = {"schema": corrections.SCHEMA + ".export", "kind": corrections.KIND, "not_a_label": True, "note": corrections.NOTE,
               "clip": clip["original_filename"], "app_clip_id": clip["id"], "corrections": doc,
               "recalculated": corrections.view(d, clip, hold_switch()),
               # ui-tidy-1228 (D-098): which basis the app's headline numbers use for this clip
               "headline_basis": headline.summary(headline.for_clip(d, clip, (store.read_optional(cid, "measures.json") or {}).get("measures")))}
        if hold_switch() and holds_route.read_contacts(d) is not None:
            out["recalculated"]["moves_list"] = corrections.moves_view(d, clip, True).get("corrected")
        stem = Path(clip["original_filename"]).stem or cid
        return Response(json.dumps(out, indent=1), media_type="application/json",
                        headers={"Content-Disposition": _disp(f"{stem}_corrections.json")})

    @app.get("/api/clips/{cid}/export/moves-csv")
    def export_moves_csv(cid: str):
        clip, d = done_clip(cid)
        mv = corrections.moves_view(d, clip, hold_switch())
        if mv["status"] == "hidden":
            raise err(409, "hidden", corrections.SWITCH_OFF)
        if mv["status"] != "ok":
            raise err(409, "not_available", mv["reason"])
        stem = Path(clip["original_filename"]).stem or cid
        return Response(corrections.moves_csv(mv), media_type="text/csv",
                        headers={"Content-Disposition": _disp(f"{stem}_moves.csv")})

    # ----------------------------------------------------------------------------- catalogue
    @app.get("/api/catalogue")
    def catalogue():
        """The measure catalogue (section 5a) with the glossary added under "glossary" (0.3.0)."""
        cat = paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")
        g = paths.CONFIG_DIR / "glossary.json"
        if g.exists():
            cat["glossary"] = paths.load_json(g)
        return cat

    @app.get("/api/version")
    def get_version():
        """App version, contract version, git commit of the running code and the pipeline preset (0.3.0)."""
        return version.info()

    # ----------------------------------------------------------------------------- storage and exports
    @app.get("/api/storage")
    def storage():
        return store.storage()

    @app.get("/api/clips/{cid}/export/csv")
    def export_csv(cid: str):
        clip = need_clip(cid)
        stem = Path(clip["original_filename"]).stem or cid
        # tips follow-up, item 4 (OD-41): the pause flag column is exported as hips_still_spans (1 inside a span in which the
        # hips stayed still); frames.csv on disk keeps its pipeline name `plateau`
        text = need_file(cid, "frames.csv").read_text()
        head, nl, rest = text.partition("\n")
        head = ",".join("hips_still_spans" if c == "plateau" else c for c in head.split(","))
        fname = f"{stem}_frames.csv"
        disp = (f'attachment; filename="{fname}"' if fname.isascii() and '"' not in fname
                else f"attachment; filename*=utf-8''{quote(fname)}")      # as starlette's FileResponse does
        return Response(head + nl + rest, media_type="text/csv", headers={"Content-Disposition": disp})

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
        """Clip report (pdf_report.py): checks, measures with status tags, plain-language text, method and limits. No frames."""
        clip = need_clip(cid)
        need_file(cid, "measures.json")
        if clip["state"] != "done":
            raise err(409, "not_ready", "The clip is not done.")
        try:
            out = pdf_report.build_for_clip(store.clip_dir(cid))
        except Exception as e:    # noqa: BLE001
            raise err(500, "pdf_failed", f"The PDF could not be made ({type(e).__name__}).")
        stem = Path(clip["original_filename"]).stem or cid
        return FileResponse(out, media_type="application/pdf", filename=f"{stem}_report.pdf")

    # ----------------------------------------------------------------------------- labelling job 6 (0.7.0): hidden labelling page
    # Reached by a direct address only (#/labelling); not in the navigation. Labels go to evaluation/labels/own_clips_v0.json
    # (CLIMB_LABELS_FILE overrides it). The system's guess stays hidden until reveal records that it was seen (D-095).
    def lab(fn, *a):
        try:
            return fn(*a)
        except labelling.LabelError as e:
            raise err(e.status, e.code, e.message)

    def lab_clip(cid: str) -> tuple[dict, Path]:
        clip = need_clip(cid)
        if clip["state"] != "done":
            raise err(409, "not_ready", "The clip is not done yet. Wait until processing has finished.")
        return clip, store.clip_dir(cid)

    @app.get("/api/labelling/clips")
    def labelling_list():
        doc = labelling.load_doc()
        by_name = {e.get("clip"): e for e in doc.get("clips", [])}
        out = []
        for cid in store.list_ids():
            clip = store.read_clip(cid)
            if not clip or clip.get("state") != "done":
                continue
            labs = (by_name.get(clip["original_filename"]) or {}).get("labellings") or []
            out.append({"id": clip["id"], "original_filename": clip["original_filename"], "created_at": clip.get("created_at"),
                        "duration_s": (clip.get("video") or {}).get("duration_s"), "labellings": [labelling._summary(l) for l in labs]})
        return {"labels_file": str(labelling.labels_path()), "clips": out}

    @app.get("/api/labelling/clips/{cid}")
    def labelling_clip(cid: str):
        clip, d = lab_clip(cid)
        return {**labelling.clip_labels(clip), "layout": labelling.layout_view(labelling.layout_for(d)),
                "video": clip["video"], "hold_layer_ran": holds_route.read_contacts(d) is not None}

    @app.post("/api/labelling/clips/{cid}/layout", status_code=201)
    def labelling_layout(cid: str):
        clip, d = lab_clip(cid)
        return labelling.layout_view(lab(labelling.make_layout, clip, d))

    @app.get("/api/labelling/clips/{cid}/reference-frame")
    def labelling_reference(cid: str):
        clip, d = lab_clip(cid)
        lay = labelling.layout_for(d)
        if lay is None or lay.get("reference") is None:
            raise err(409, "not_available", "This clip has no reference frame yet. Find the holds first.")
        return FileResponse(lay["reference"], media_type="image/jpeg")

    @app.post("/api/labelling/clips/{cid}/labellings", status_code=201)
    def labelling_start(cid: str):
        clip, _d = lab_clip(cid)
        return labelling.start_labelling(clip)

    @app.put("/api/labelling/clips/{cid}/labellings/{lid}")
    async def labelling_save(cid: str, lid: str, request: Request):
        clip, d = lab_clip(cid)
        body = await _body(request)
        return lab(labelling.save_labelling, clip, d, lid, body)

    @app.post("/api/labelling/clips/{cid}/labellings/{lid}/reveal")
    def labelling_reveal(cid: str, lid: str):
        clip, d = lab_clip(cid)
        return labelling.guess_with_compare(clip, d, lab(labelling.reveal, clip, lid))

    @app.get("/api/labelling/clips/{cid}/labellings/{lid}/guess")
    def labelling_guess(cid: str, lid: str):
        clip, d = lab_clip(cid)
        return labelling.guess_with_compare(clip, d, lab(labelling.seen_labelling, clip, lid))

    @app.get("/api/filming-guide")
    def filming_guide():
        """Job 9 (D-101, contract 0.10.0): docs/FILMING_GUIDE.md as written, the one source of the guide (first-use dialog and
        Method page). The front end reads its headings and lines (js/guide.js). No session list since guide-and-log-tidy."""
        f = paths.REPO / "docs" / "FILMING_GUIDE.md"
        if not f.exists():
            raise err(409, "not_available", "The filming guide file is missing (docs/FILMING_GUIDE.md).")
        return {"source": "docs/FILMING_GUIDE.md", "markdown": f.read_text(encoding="utf-8"), "decision_refs": ["D-101"]}

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def unknown(rest: str):
        raise err(404, "not_found", "No such endpoint.")

    if paths.FRONTEND_DIR.exists():
        app.mount("/", NoCacheStatic(directory=paths.FRONTEND_DIR, html=True), name="frontend")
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


def _disp(fname: str) -> str:
    """Content-Disposition for a download, as starlette's FileResponse writes it."""
    return (f'attachment; filename="{fname}"' if fname.isascii() and '"' not in fname
            else f"attachment; filename*=utf-8''{quote(fname)}")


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
        offline.apply()            # job 9 (D-100): no model library reaches the network, in this process or its subprocesses
        app = create_app()
    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(get_app(), host="127.0.0.1", port=8765, log_level="info")
