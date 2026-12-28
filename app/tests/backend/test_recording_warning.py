"""Job 9 (D-101) and finish-1228-merge (DECISIONS.md D-102, contract 0.11.0): a comparison shows ONE 'Compare with care'
warning (`caution`), never two. Each cause is one line of it: the camera-motion check, the picture size (camera position and
hip speed), the frame rate, the robustness-check line once after them, the basis (D-098), then the Route page's standing
sentence. Synthetic clips only. Cases: only the camera check differs; only the frame rate; only the picture size; picture size
and frame rate; nothing (no warning); plus a test that fails if one comparison carries two separate warnings."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.backend import comparison, paths, server
from test_tips import _pelvis_path, write_clip

A, B, C = "c_0000ab01", "c_0000ab02", "c_0000ab03"
KEY = "'similar' must not be read as 'the same'"
END = "Camera position was not checked. Compare with care."
OLD_KEYS = ("warn_camera", "warn_camera_moved", "warn_size", "warn_recording", "warn_recording_what", "recording_item", "warn_basis")


@pytest.fixture()
def pair(client):
    (client.data_dir / "clips").mkdir(exist_ok=True)
    dirs = {cid: write_clip(client.data_dir, cid, _pelvis_path(), name=f"SYNTH_{cid[-2:]}.MOV") for cid in (A, B, C)}
    rid = client.post("/api/routes", json={"name": "R"}).json()["id"]
    for cid in dirs:
        assert client.patch(f"/api/clips/{cid}", json={"route_id": rid}).status_code == 200
    client.rid, client.dirs = rid, dirs
    return client


def _video(c, cid, **v):
    p = c.dirs[cid] / "clip.json"
    clip = paths.load_json(p)
    clip["video"].update(v)
    paths.write_json_atomic(p, clip)


def _camera(c, cid, result):
    p = c.dirs[cid] / "checks.json"
    checks = [x for x in paths.load_json(p) if x["id"] != "camera_motion"]
    paths.write_json_atomic(p, checks + [{"id": "camera_motion", "label": "Camera motion", "result": result, "value": None, "detail": "x"}])


def _cmp(c, *ids):
    r = c.get(f"/api/routes/{c.rid}/compare?clips={','.join(ids)}")
    assert r.status_code == 200
    return r.json()


def _one_warning(res):
    """Fails if two separate warnings show for one comparison: the two-attempt comparison has no list of warnings, its
    caution is one object, each line is a different cause, and 'Compare with care' appears once."""
    cmp_ = res["comparison"]
    assert "warnings" not in cmp_, "comparison.warnings is gone in 0.11.0 (D-102)"
    cau = cmp_["caution"]
    if cau is None:
        return None
    assert isinstance(cau, dict) and cau["title"] == "Compare with care"
    ids = [x["id"] for x in cau["lines"]]
    assert len(ids) == len(set(ids)), ids
    assert ids[-1] == "end" and cau["lines"][-1]["text"] == END
    assert cau["text"] == " ".join(x["text"] for x in cau["lines"])
    assert cau["text"].count("Compare with care") == 1, cau["text"]
    return cau


def test_nothing_differs_no_warning(pair):
    r = _cmp(pair, A, B)
    assert _one_warning(r) is None and r["caution"] is None
    assert r["recording"]["differs"] is False and "warning" not in r["recording"]
    assert r["warning"] == END          # the standing sentence; the page shows it alone, as before


def test_only_camera_check_differs(pair):
    _camera(pair, B, "warn")
    cau = _one_warning(_cmp(pair, A, B))
    assert cau["causes"] == ["camera_motion"]
    assert "camera-motion check differs" in cau["text"] and "same camera position" in cau["text"] and KEY not in cau["text"]


def test_camera_moved_in_both(pair):
    _camera(pair, A, "warn")
    _camera(pair, B, "warn")
    assert _one_warning(_cmp(pair, A, B))["causes"] == ["camera_moved"]


def test_only_frame_rate_differs(pair):
    _video(pair, B, fps=60.0)
    r = _cmp(pair, A, B)
    assert r["recording"]["frame_rate_differs"] and not r["recording"]["picture_size_differs"]
    cau = _one_warning(r)
    assert cau["causes"] == ["frame_rate"]
    t = cau["text"]
    assert "frame rate differs" in t and "60 frames per second" in t and "10 frames per second" in t and KEY in t
    assert "picture size differs" not in t


def test_only_picture_size_differs_keeps_the_camera_position_cause(pair):
    _video(pair, B, width=720, height=1280)
    cau = _one_warning(_cmp(pair, A, B))
    assert cau["causes"] == ["picture_size"]
    t = cau["text"]
    assert "picture size differs" in t and "720 x 1280 pixels" in t and "1000 x 1000 pixels" in t
    assert "camera was in a different place" in t and "may come from the camera" in t    # the old camera-position cause
    assert "Hip speed also changes with picture size" in t and KEY in t                 # the job 9 cause


def test_picture_size_and_frame_rate_both_differ(pair):
    _video(pair, B, fps=60.0, width=720, height=1280)
    cau = _one_warning(_cmp(pair, A, B))
    assert cau["causes"] == ["picture_size", "frame_rate"]
    assert [x["id"] for x in cau["lines"]] == ["picture_size", "frame_rate", "speed_check", "end"]
    assert cau["text"].count(KEY) == 1


def test_every_cause_at_once_is_still_one_warning(pair):
    _camera(pair, B, "warn")
    _video(pair, B, fps=60.0, width=720, height=1280)
    assert pair.put(f"/api/clips/{A}/corrections/window", json={"start_s": 1.0, "end_s": 8.0}).status_code == 200
    cau = _one_warning(_cmp(pair, A, B))
    assert cau["causes"] == ["camera_motion", "picture_size", "frame_rate", "basis"]
    assert "different bases" in cau["text"]


def test_route_table_caution_covers_every_attempt_asked(pair):
    _video(pair, C, fps=60.0)
    r = _cmp(pair, A, B, C)
    assert "comparison" not in r and r["recording"]["frame_rate_differs"]
    assert [x["id"] for x in r["recording"]["clips"]] == [A, B, C]
    assert r["caution"]["causes"] == ["frame_rate"] and r["caution"]["lines"][-1]["text"] == END
    one = _cmp(pair, A)
    assert one["recording"]["differs"] is False and one["caution"] is None


def test_one_phone_setting_read_two_ways_is_the_same(pair):
    _video(pair, A, fps=29.97)
    _video(pair, B, fps=30.0)
    assert _cmp(pair, A, B)["recording"]["frame_rate_differs"] is False
    _video(pair, B, fps=25.0)
    assert _cmp(pair, A, B)["recording"]["frame_rate_differs"] is True


def test_shape_0_11_0(pair):
    r = _cmp(pair, A, B)
    assert set(r) == {"warning", "clips", "comparison", "recording", "caution"}
    assert set(r["recording"]) == {"frame_rate_differs", "picture_size_differs", "differs", "clips", "fps_tolerance_share", "decision_refs"}
    assert "caution" in r["comparison"] and "warnings" not in r["comparison"]


def test_standing_sentence_is_one_text():
    W = paths.load_json(comparison.WORDING)
    assert W["caution_end"] == server.COMPARE_WARNING == END
    for k in OLD_KEYS:
        assert k not in W, k


def test_nothing_in_the_repo_reads_the_removed_fields():
    """`comparison.warnings`, `recording.warning` and the old wording keys are gone (0.11.0): no code reads them."""
    root = Path(__file__).resolve().parents[3]
    pats = ["comparison.warnings", "C.warnings", "recording.warning", '["warnings"]', "rec.warning", 'rec["warning"]',
            *[f'W["{k}"]' for k in OLD_KEYS], *[f"WORD.{k}" for k in OLD_KEYS]]
    hits = []
    for sub in ("app/backend", "app/frontend/js", "app/frontend/mock", "app/tools", "evaluation", "validation", "src"):
        if not (root / sub).is_dir():
            continue
        for p in (root / sub).rglob("*"):
            if p.suffix in (".py", ".js", ".mjs") and "node_modules" not in p.parts and p.is_file():
                s = p.read_text(errors="ignore")
                hits += [f"{p.relative_to(root)}: {x}" for x in pats if x in s]
    assert hits == []


def test_rule_function_directly():
    v = lambda fps, w, h: {"video": {"fps": fps, "width": w, "height": h}}  # noqa: E731
    assert comparison.recording([v(30, 1080, 1920), v(30, 1080, 1920)])["differs"] is False
    assert comparison.recording([v(30, 1080, 1920), v(30, 1920, 1080)])["picture_size_differs"] is True   # turned picture
    assert comparison.recording([v(None, 1080, 1920), v(30, 1080, 1920)])["differs"] is False             # unknown is not a difference


def test_caution_wording_reading_grade_in_range():
    """Each line of the caution, filled as for two attempts, reads at most at grade 8 (the limit used for the filming guide,
    D-101; no literature source) and the whole warning with every cause too."""
    from test_filming_guide import MAX_FK, _readability
    rd = _readability()
    W = paths.load_json(comparison.WORDING)
    a, b = "IMG_2412.MOV (26 Dec 2026, 10:00 UTC)", "IMG_2419.MOV (27 Dec 2026, 10:00 UTC)"
    lines = [W["cause_camera_motion"].format(a=a, b=b, ra="ok", rb="warning"), W["cause_camera_moved"].format(which="both attempts"),
             W["cause_picture_size"].format(details=f"{a}: 1080 x 1920 pixels; {b}: 720 x 1280 pixels"),
             W["cause_frame_rate"].format(details=f"{a}: 30 frames per second; {b}: 60 frames per second"), W["speed_check"],
             W["cause_basis"].format(corrected=a, whole=b, window="1 s to 8 s"), W["caution_end"]]
    grades = {t[:40]: rd.fk(rd.sentences(t)) for t in lines}
    assert all(g <= MAX_FK for g in grades.values()), grades
    assert rd.fk(rd.sentences(" ".join(lines))) <= MAX_FK
