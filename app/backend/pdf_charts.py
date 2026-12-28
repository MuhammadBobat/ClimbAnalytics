"""Vector charts and their text equivalents for the PDF report (second overnight run, phase 2).

Both charts are drawn as vector shapes (reportlab.graphics) from the clip's saved frames.csv; no video frame or image is
used. (a) Hip speed over time (frames.csv `pelvis_speed_torso_per_s`, D-036) with the pauses (`plateau`, D-060) as hatched,
numbered bands, so they do not rely on colour. (b) The four-state timeline (`state`, D-035) as one labelled lane per state.
The text equivalent of each chart is a table in 5 s bins (W3C WAI Images Tutorial, complex images: a chart needs a text
equivalent of its data; app/REFERENCES_VERIFIED.md, reference 5). Nothing here computes a measure: the bins only describe
the plotted values (median, lowest and highest of the frames in the bin; seconds in pauses and in each state).
Colours were checked for protan and deutan simulation (Machado et al. 2009, reference 2) with a11y/cvd_sim.py --pdf.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

BIN_S = 5.0
STATE_ORDER = ["immobility", "postural_regulation", "hold_interaction", "traction", "unknown"]
# Fill colours of the timeline lanes and the chart line. Lane position and label carry the state, so colour is never the
# only cue. Checked with a11y/cvd_sim.py --pdf (protan and deutan only; tritan types are not covered by reference 2).
CHART_COLOURS = {
    "line": "#1d3f6e",
    "pause_fill": "#e3e3e3",
    "pause_hatch": "#555555",
    "immobility": "#56b4e9",
    "postural_regulation": "#e69f00",
    "hold_interaction": "#009e73",
    "traction": "#cc79a7",
    "unknown": "#ffffff",
}


def read_frames(path: Path) -> dict | None:
    """t, speed (None where missing), plateau flags and states from frames.csv; None if the file is missing."""
    path = Path(path)
    if not path.exists():
        return None
    t, speed, plateau, state = [], [], [], []
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            t.append(float(row["t_s"]) if row.get("t_s") not in (None, "") else None)
            s = row.get("pelvis_speed_torso_per_s")
            speed.append(float(s) if s not in (None, "") else None)
            plateau.append(row.get("plateau") == "1")
            state.append(row.get("state") or "unknown")
    return {"t": t, "speed": speed, "plateau": plateau, "state": state}


def runs(flags: list) -> list[tuple[int, int, object]]:
    """Runs of equal values: (first index, last index, value)."""
    out = []
    for i, v in enumerate(flags):
        if out and out[-1][2] == v:
            out[-1] = (out[-1][0], i, v)
        else:
            out.append((i, i, v))
    return out


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def bins(fr: dict, fps: float, duration: float) -> list[dict]:
    """5 s bins: from, to, frames with a hip speed, median / lowest / highest hip speed, seconds in pauses, seconds per state."""
    n_bins = max(1, math.ceil(duration / BIN_S - 1e-9))
    out = []
    for b in range(n_bins):
        a, z = b * BIN_S, min(duration, (b + 1) * BIN_S)
        idx = [i for i, ti in enumerate(fr["t"]) if ti is not None and a <= ti < z + (1e-9 if b == n_bins - 1 else 0)]
        sp = [fr["speed"][i] for i in idx if fr["speed"][i] is not None]
        out.append({"from": a, "to": z, "n_speed": len(sp),
                    "median": _median(sp) if sp else None, "low": min(sp) if sp else None, "high": max(sp) if sp else None,
                    "pause_s": sum(1 for i in idx if fr["plateau"][i]) / fps,
                    "state_s": {s: sum(1 for i in idx if fr["state"][i] == s) / fps for s in STATE_ORDER}})
    return out


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    e = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * e >= v:
            return m * e
    return 10 * e


def _tick_step(duration: float) -> float:
    for s in (1, 2, 5, 10, 20, 30, 60):
        if duration / s <= 9:
            return s
    return 120


def _hatch(group, x0, y0, x1, y1, step, colour, width=0.5):
    """Diagonal hatch lines clipped to the rectangle (x0, y0)-(x1, y1), drawn as plain line segments."""
    from reportlab.graphics.shapes import Line
    w, h = x1 - x0, y1 - y0
    c = -h
    while c < w:
        # line x - x0 = c + (y - y0): from the bottom edge or the left edge up to the top edge or the right edge
        pa = (x0 + max(c, 0), y0 + max(-c, 0))
        pb = (x0 + min(c + h, w), y0 + min(w - c, h))
        if pb[0] > pa[0]:
            group.add(Line(pa[0], pa[1], pb[0], pb[1], strokeColor=colour, strokeWidth=width))
        c += step


def hip_speed_chart(fr: dict, fps: float, duration: float, width: float, height: float, pause_list: list[dict] | None = None,
                    shade: tuple[float, float] | None = None):
    """Drawing of hip speed over time with numbered, hatched pause bands. Returns (drawing, pause_runs).
    Tips job, phase 1 (OD-34): the bands come from `pause_list` (backend/pauses.py, one band per pause, so two pauses that
    touch stay two numbered bands). Without it the old runs of the 0/1 plateau column are drawn (they can merge pauses).
    An empty list draws no band (tips follow-up, OD-41: the pauses are hidden while the measure is checked).
    `shade` (ui-tidy-1228, D-098 item 7): the climber's corrected start and end, a light fill with a dashed outline; the
    line still covers the whole clip."""
    from reportlab.graphics.shapes import Drawing, Group, Line, PolyLine, Rect, String
    from reportlab.lib import colors
    C = {k: colors.HexColor(v) for k, v in CHART_COLOURS.items()}
    d = Drawing(width, height)
    left, right, bottom, top = 40, 8, 26, 27     # top: pause numbers (3 to 10 pt above the plot) below the unit label (18 pt up)
    pw, ph = width - left - right, height - bottom - top
    vals = [v for v in fr["speed"] if v is not None]
    ymax = _nice_max(max(vals) * 1.05) if vals else 1.0
    sx = lambda t: left + pw * (t / duration if duration else 0)   # noqa: E731
    sy = lambda v: bottom + ph * (v / ymax)                        # noqa: E731
    # pauses: light fill, diagonal hatch, number above (not colour alone)
    if pause_list is not None:
        spans = [(p["start_s"], p["end_s"]) for p in pause_list]
        pruns = [(p["first"], p["last"]) for p in pause_list]
    else:
        pruns = [(a, b) for a, b, v in runs(fr["plateau"]) if v]
        spans = [(fr["t"][a] or a / fps, fr["t"][b + 1] if b + 1 < len(fr["t"]) and fr["t"][b + 1] is not None else (b + 1) / fps)
                 for a, b in pruns]
    if shade is not None:
        x0, x1 = sx(shade[0]), max(sx(shade[1]), sx(shade[0]) + 1)
        d.add(Rect(x0, bottom, x1 - x0, ph, fillColor=C["pause_fill"], strokeColor=C["pause_hatch"], strokeWidth=0.6,
                   strokeDashArray=[3, 2]))
    g = Group()
    for k, (t0, t1) in enumerate(spans, 1):
        x0, x1 = sx(t0), max(sx(t1), sx(t0) + 1)
        g.add(Rect(x0, bottom, x1 - x0, ph, fillColor=C["pause_fill"], strokeColor=C["pause_hatch"], strokeWidth=0.5))
        _hatch(g, x0, bottom, x1, bottom + ph, 4, C["pause_hatch"])
        g.add(String((x0 + x1) / 2, bottom + ph + 3, str(k), fontName="Helvetica-Bold", fontSize=7, textAnchor="middle"))
    d.add(g)
    # axes and grid
    for k in range(5):
        v = ymax * k / 4
        d.add(Line(left, sy(v), left + pw, sy(v), strokeColor=colors.HexColor("#bbbbbb"), strokeWidth=0.3))
        d.add(String(left - 4, sy(v) - 2.5, f"{v:.2f}".rstrip("0").rstrip(".") if v else "0", fontName="Helvetica", fontSize=7, textAnchor="end"))
    step = _tick_step(duration)
    t = 0.0
    while t <= duration + 1e-9:
        d.add(Line(sx(t), bottom, sx(t), bottom - 3, strokeColor=colors.black, strokeWidth=0.5))
        d.add(String(sx(t), bottom - 11, f"{t:g} s", fontName="Helvetica", fontSize=7, textAnchor="middle"))
        t += step
    d.add(Line(left, bottom, left + pw, bottom, strokeColor=colors.black, strokeWidth=0.6))
    d.add(Line(left, bottom, left, bottom + ph, strokeColor=colors.black, strokeWidth=0.6))
    d.add(String(left, height - 8, "torso lengths per second", fontName="Helvetica", fontSize=7))
    d.add(String(left + pw / 2, 2, "time from the start of the clip", fontName="Helvetica", fontSize=7, textAnchor="middle"))
    # the line, broken where there is no value
    seg: list[float] = []
    for ti, v in zip(fr["t"], fr["speed"]):
        if v is None or ti is None:
            if len(seg) >= 4:
                d.add(PolyLine(seg, strokeColor=C["line"], strokeWidth=0.9))
            seg = []
            continue
        seg += [sx(ti), sy(v)]
    if len(seg) >= 4:
        d.add(PolyLine(seg, strokeColor=C["line"], strokeWidth=0.9))
    if not vals:
        d.add(String(left + pw / 2, bottom + ph / 2, "No hip speed values in this clip.", fontName="Helvetica", fontSize=9, textAnchor="middle"))
    return d, pruns


def hip_speed_legend(width: float, pauses: bool = True, shade: bool = False):
    """pauses=False (tips follow-up, OD-41): the legend has no pause key, because no pause band is drawn. shade=True
    (ui-tidy-1228): a key for the shaded corrected start and end."""
    from reportlab.graphics.shapes import Drawing, Line, Rect, String
    from reportlab.lib import colors
    C = {k: colors.HexColor(v) for k, v in CHART_COLOURS.items()}
    d = Drawing(width, 14)
    d.add(Line(40, 7, 60, 7, strokeColor=C["line"], strokeWidth=1.2))
    d.add(String(64, 4.5, "Hip speed", fontName="Helvetica", fontSize=8))
    if shade:
        d.add(Rect(130, 2, 18, 10, fillColor=C["pause_fill"], strokeColor=C["pause_hatch"], strokeWidth=0.6, strokeDashArray=[3, 2]))
        d.add(String(152, 4.5, "Your corrected start and end (shaded)", fontName="Helvetica", fontSize=8))
    if not pauses:
        return d
    d.add(Rect(130, 2, 18, 10, fillColor=C["pause_fill"], strokeColor=C["pause_hatch"], strokeWidth=0.5))
    from reportlab.graphics.shapes import Group
    g = Group()
    _hatch(g, 130, 2, 148, 12, 4, C["pause_hatch"])
    d.add(g)
    d.add(String(152, 4.5, "Pause of 3 s or more (hatched, numbered above the chart)", fontName="Helvetica", fontSize=8))
    return d


def timeline_chart(fr: dict, fps: float, duration: float, width: float, names: dict[str, str],
                   shade: tuple[float, float] | None = None):
    """Drawing of the four-state timeline: one lane per state (label at the left), a bar wherever the clip was in it.
    `shade` (ui-tidy-1228, D-098 item 7): dashed lines across every lane at the corrected start and end."""
    from reportlab.graphics.shapes import Drawing, Group, Line, Rect, String
    from reportlab.lib import colors
    C = {k: colors.HexColor(v) for k, v in CHART_COLOURS.items()}
    lane_h, gap, label_w, right, bottom = 11, 4, 118, 8, 24
    height = bottom + len(STATE_ORDER) * (lane_h + gap) + 4
    d = Drawing(width, height)
    pw = width - label_w - right
    sx = lambda t: label_w + pw * (t / duration if duration else 0)   # noqa: E731
    state_runs = runs(fr["state"])
    for k, s in enumerate(STATE_ORDER):
        y = bottom + (len(STATE_ORDER) - 1 - k) * (lane_h + gap)
        d.add(String(label_w - 6, y + 3, names.get(s, s), fontName="Helvetica", fontSize=7.5, textAnchor="end"))
        d.add(Rect(label_w, y, pw, lane_h, fillColor=None, strokeColor=colors.HexColor("#999999"), strokeWidth=0.4))
        g = Group()
        for a, b, v in state_runs:
            if v != s and not (s == "unknown" and v not in STATE_ORDER):
                continue
            t0 = fr["t"][a] if fr["t"][a] is not None else a / fps
            t1 = fr["t"][b + 1] if b + 1 < len(fr["t"]) and fr["t"][b + 1] is not None else (b + 1) / fps
            x0, x1 = sx(t0), max(sx(t1), sx(t0) + 0.6)
            g.add(Rect(x0, y, x1 - x0, lane_h, fillColor=C[s], strokeColor=colors.HexColor("#333333") if s == "unknown" else None,
                       strokeWidth=0.4))
            if s == "unknown":
                _hatch(g, x0, y, x1, y + lane_h, 3, colors.HexColor("#777777"), 0.4)
        d.add(g)
    if shade is not None:
        top_y = bottom + len(STATE_ORDER) * (lane_h + gap) - gap
        for tt in shade:
            d.add(Line(sx(tt), bottom - 1, sx(tt), top_y + 1, strokeColor=colors.black, strokeWidth=0.8, strokeDashArray=[3, 2]))
    step = _tick_step(duration)
    t = 0.0
    while t <= duration + 1e-9:
        d.add(Line(sx(t), bottom - 2, sx(t), bottom - 5, strokeColor=colors.black, strokeWidth=0.5))
        d.add(String(sx(t), bottom - 13, f"{t:g} s", fontName="Helvetica", fontSize=7, textAnchor="middle"))
        t += step
    d.add(String(label_w + pw / 2, 1, "time from the start of the clip", fontName="Helvetica", fontSize=7, textAnchor="middle"))
    return d
