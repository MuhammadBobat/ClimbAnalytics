"""Job 9 (DECISIONS.md D-101, contract 0.10.0): the comparison warns when attempts differ in frame rate or picture size.
Synthetic clips only. Four cases: the same, a different frame rate, a different size, both different; plus the rule's
edges (29.97 and 30 are one setting; a clip on its own never warns) and the additive shape."""
from __future__ import annotations

import pytest

from app.backend import comparison, paths
from test_tips import _pelvis_path, write_clip

A, B, C = "c_0000ab01", "c_0000ab02", "c_0000ab03"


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


def _cmp(c, *ids):
    r = c.get(f"/api/routes/{c.rid}/compare?clips={','.join(ids)}")
    assert r.status_code == 200
    return r.json()


def _rec_warnings(res):
    return [w for w in res["comparison"]["warnings"] if "'similar' must not be read as 'the same'" in w]


def test_same_settings_no_warning(pair):
    r = _cmp(pair, A, B)
    assert r["recording"]["differs"] is False and r["recording"]["warning"] is None
    assert _rec_warnings(r) == []


def test_different_frame_rate(pair):
    _video(pair, B, fps=60.0)
    r = _cmp(pair, A, B)
    rec = r["recording"]
    assert rec["frame_rate_differs"] and not rec["picture_size_differs"]
    [w] = _rec_warnings(r)
    assert "different frame rates" in w and "60 frames per second" in w and "10 frames per second" in w
    assert "Compare with care." in w and w == rec["warning"].replace("SYNTH_01.MOV", r["comparison"]["a"]["name"]).replace("SYNTH_02.MOV", r["comparison"]["b"]["name"])


def test_different_picture_size(pair):
    _video(pair, B, width=720, height=1280)
    r = _cmp(pair, A, B)
    assert r["recording"]["picture_size_differs"] and not r["recording"]["frame_rate_differs"]
    [w] = _rec_warnings(r)
    assert "different picture sizes" in w and "720 x 1280 pixels" in w and "1000 x 1000 pixels" in w
    # the older camera-position warning about size stays beside it (additive change)
    assert any("picture size differs" in x for x in r["comparison"]["warnings"])


def test_both_different(pair):
    _video(pair, B, fps=60.0, width=720, height=1280)
    r = _cmp(pair, A, B)
    assert r["recording"]["frame_rate_differs"] and r["recording"]["picture_size_differs"]
    [w] = _rec_warnings(r)
    assert "different frame rates and picture sizes" in w


def test_one_phone_setting_read_two_ways_is_the_same(pair):
    _video(pair, A, fps=29.97)
    _video(pair, B, fps=30.0)
    assert _cmp(pair, A, B)["recording"]["frame_rate_differs"] is False
    _video(pair, B, fps=25.0)
    assert _cmp(pair, A, B)["recording"]["frame_rate_differs"] is True


def test_route_level_covers_every_attempt_asked(pair):
    _video(pair, C, fps=60.0)
    r = _cmp(pair, A, B, C)
    assert "comparison" not in r and r["recording"]["frame_rate_differs"]
    assert [x["id"] for x in r["recording"]["clips"]] == [A, B, C]
    assert _cmp(pair, A)["recording"]["differs"] is False


def test_shape_is_additive(pair):
    r = _cmp(pair, A, B)
    assert {"warning", "clips", "comparison", "recording"} <= set(r)
    assert set(r["recording"]) == {"frame_rate_differs", "picture_size_differs", "differs", "clips", "fps_tolerance_share", "warning", "decision_refs"}
    assert r["warning"] == "Camera position was not checked. Compare with care."


def test_rule_function_directly():
    v = lambda fps, w, h: {"video": {"fps": fps, "width": w, "height": h}}  # noqa: E731
    assert comparison.recording([v(30, 1080, 1920), v(30, 1080, 1920)])["differs"] is False
    assert comparison.recording([v(30, 1080, 1920), v(30, 1920, 1080)])["picture_size_differs"] is True   # turned picture
    assert comparison.recording([v(None, 1080, 1920), v(30, 1080, 1920)])["differs"] is False             # unknown is not a difference
