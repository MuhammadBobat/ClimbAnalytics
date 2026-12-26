"""PDF export of one clip (CONTRACT.md 0.1.5, rebuilt in 0.3.0; GET /clips/{id}/export/pdf). Library: reportlab.

Order (second overnight run, phase 2): (1) a front page that reads at a glance: clip, length, warnings, a few headline
numbers; (2) the two main charts, drawn as vector shapes from frames.csv (pdf_charts.py), each with a caption ending in a
pointer to its data table and a one-sentence summary built from existing measures only; (3) the full measure table, in the
catalogue's groups, and the input checks; (4) what each measure means, one shared explanation per group; (5) method and
limits; (6) an appendix "Chart data" with each chart's data in 5 s bins. The written-evaluation slot (SLOTS) stays out
until its content exists. No video frame or image is ever put in the PDF. Every page has a footer with the version facts.
Not a tagged PDF: reportlab 5.2.0 has no structure-tree (tagging) support, so screen readers get untagged text.
Nothing here computes a measure: every number comes from measures.json, checks.json or the plotted frames.csv values.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from . import measure_rows, paths, pdf_charts, version

STATUS_TEXT = {"available": "Available", "exploratory": "Exploratory", "reference": "Reference", "not_available": "Not available"}
CHECK_TEXT = {"ok": "Ok", "info": "Info", "warn": "Warning", "unknown": "Unknown"}
# Labelled slots of the shell. "charts" is now always drawn (phase 2); "evaluation" only when content is passed.
SLOTS = [("charts", "Main charts"), ("evaluation", "Written evaluation")]
OBS_TITLE = "Written observations"            # job 3, phase 5 (OD-28): shown when the Settings switch is on (default)
TIPS_TITLE = "Things to try"                  # tips job, phase 5 (OD-30): page 1, after the headline numbers, same switch
HEADLINE = ["pelvis_speed_median", "plateau_count", "state_share_unknown"]      # front page (OD-19)
METHOD_NOTE = [
    "Every speed and position measure assumes a fixed camera, square-on to the wall. Movement towards or away from the wall "
    "is not measured (DECISIONS.md D-008).",
    "Holds, route and contacts are not available in this version.",
    "Things to try (when switched on in Settings) are rule-based ideas to test, each with what the app measured, its "
    "evidence and its limits. They are exploratory and have not been checked for this app. The written observations list "
    "the pauses and say when the input or the body points were a problem.",
    "The draft climb window (start and three possible ends, from the body points only) is not used here: every measure in "
    "this report uses the whole clip.",
    "Every measure carries a status tag. Exploratory means it rests on a decision that is still proposed, not validated.",
    "The plain-language text is a draft. The names of the timeline lanes are a draft too.",
    "This PDF is not tagged for screen readers. The data of each chart is given as a table in the appendix.",
]


def _fmt_date(iso: str | None) -> str:
    if not iso:
        return "Not available"
    try:
        d = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return iso
    return d.strftime("%d %b %Y, %H:%M UTC")


def _secs(s) -> str:
    if s is None:
        return "Not available"
    m, r = divmod(float(s), 60)
    return f"{int(m)} min {r:.1f} s" if m else f"{r:.1f} s"


def _num(v, nd=3) -> str:
    if v is None:
        return "Not available"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        s = f"{float(v):.{nd}f}"
        return s.rstrip("0").rstrip(".") if "." in s else s
    return str(v)


def _state_names(catalogue: dict) -> dict[str, str]:
    g = catalogue.get("glossary") or {}
    names = {s["id"]: s["name"] for s in g.get("states", [])}
    return {s: names.get(s, s.replace("_", " ").capitalize()) for s in pdf_charts.STATE_ORDER}


def _calmer_line(catalogue: dict) -> str:
    """The glossary's one plain line for the 'Calmer moments' lane (job 3, phase 1), followed by a space; '' if absent."""
    g = catalogue.get("glossary") or {}
    line = next((s.get("means") for s in g.get("states", []) if s.get("id") == "immobility"), None)
    return f"{line} " if line else ""


def _summary_speed(mv: dict, n_pauses: int | None) -> str:
    med, p90, tot = mv.get("pelvis_speed_median"), mv.get("pelvis_speed_p90"), mv.get("plateau_total_s")
    if med is None:
        return "There are no hip speed values in this clip, so the chart is empty."
    pause = ("the pauses could not be found" if n_pauses is None else "there were no pauses of 3 s or more" if n_pauses == 0 else
             f"there {'was' if n_pauses == 1 else 'were'} {n_pauses} pause{'s' if n_pauses != 1 else ''} of 3 s or more"
             f"{f', {_num(tot, 1)} s in total' if tot is not None else ''}")
    return (f"The typical hip speed was {_num(med)} torso lengths per second, one measured moment in ten was faster than "
            f"{_num(p90)}, and {pause}.")


def _summary_states(mv: dict, names: dict) -> str:
    shares = {s: mv.get(f"state_share_{s}") for s in pdf_charts.STATE_ORDER[:4]}
    known = {s: v for s, v in shares.items() if v is not None}
    unk = mv.get("state_share_unknown")
    if not known:
        return "The app could not judge any part of this clip, so only the last lane has bars."
    top = max(known, key=known.get)
    return (f"Of the judged moments, the largest share was '{names[top]}' ({_pct(known[top])}); "
            f"the app could not judge {_pct(unk or 0)} of the whole clip.")


def _pct(x: float) -> str:
    """A share as a whole percent; a share above 0 that would round to 0% is written "less than 1%"."""
    return "less than 1%" if 0 < x < 0.005 else f"{round(x * 100)}%"


def build(out: Path, clip: dict, checks: list[dict], measures: list[dict], catalogue: dict,
          slots: dict | None = None, frames: dict | None = None, extras: dict | None = None) -> Path:
    """Write the PDF to `out`. `frames` is pdf_charts.read_frames(frames.csv) (None: the charts say not available).
    `slots` may carry flowables for "evaluation" (drawn only when given). Built twice, so that the captions can name the page
    of the appendix tables."""
    pages: dict[str, int] = {}
    _build(io.BytesIO(), clip, checks, measures, catalogue, slots or {}, frames, pages, record=True, extras=extras or {})
    final = Path(out)
    tmp = final.with_name(final.name + ".tmp")
    with tmp.open("wb") as f:
        _build(f, clip, checks, measures, catalogue, slots or {}, frames, pages, record=False, extras=extras or {})
    tmp.replace(final)
    return final


def _build(target, clip, checks, measures, catalogue, slots, frames, pages, record, extras=None):
    extras = extras or {}
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (CondPageBreak, Flowable, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                    Table, TableStyle)

    class Anchor(Flowable):
        """Records the page it lands on (first pass) for the captions' page pointers."""
        def __init__(self, key):
            super().__init__()
            self.key, self.width, self.height = key, 0, 0

        def draw(self):
            if record:
                pages[self.key] = self.canv.getPageNumber()

    cat = {m["id"]: m for m in catalogue.get("measures", [])}
    mv = {m["id"]: m.get("value") for m in measures}
    names = _state_names(catalogue)
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontName="Helvetica", fontSize=10, leading=14)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=colors.HexColor("#444444"))
    caption = ParagraphStyle("caption", parent=body, fontSize=9, leading=12, spaceBefore=2)
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=20, leading=24, alignment=0, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=10, keepWithNext=1)
    h3 = ParagraphStyle("h3", parent=ss["Heading3"], fontName="Helvetica-Bold", fontSize=10.5, leading=13, spaceBefore=6, keepWithNext=1)
    big = ParagraphStyle("big", parent=body, fontName="Helvetica-Bold", fontSize=16, leading=19)
    P = lambda t, st=body: Paragraph(escape(str(t)), st)   # noqa: E731
    R = lambda t, st=body: Paragraph(t, st)                # noqa: E731  (text with <b> markup, already safe)
    line_style = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                  ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
                  ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#999999"))]
    W = A4[0] - 40 * mm
    v = clip.get("video") or {}
    fps = v.get("fps") or 30.0
    duration = (len(frames["t"]) / fps) if frames and frames["t"] else (v.get("duration_s") or 0)
    page_of = lambda k: pages.get(k) or "?"   # noqa: E731
    used = clip.get("settings_used") or {}

    # ---------------------------------------------------------------- (1) front page
    warns = [c for c in checks if c.get("result") == "warn"]
    story = [P("Clip report", h1), P(clip.get("original_filename") or clip.get("id"), h2)]
    facts = [["Length", _secs(v.get("duration_s"))],
             ["Frames", f"{v.get('n_frames', 'Not available')} at {_num(v.get('fps'), 2)} per second"],
             ["Picture size", f"{v.get('width', '?')} x {v.get('height', '?')} pixels (upright)"],
             ["Uploaded", _fmt_date(clip.get("created_at"))],
             ["Report made", datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")]]
    t = Table(facts, colWidths=[35 * mm, W - 35 * mm])
    t.setStyle(TableStyle([("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5), ("FONT", (1, 0), (1, -1), "Helvetica", 9.5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    story += [t, Spacer(1, 5 * mm), P(f"Warnings: {len(warns)}" if warns else "Warnings: none", h2)]
    if warns:
        bold = ParagraphStyle("wb", parent=body, fontName="Helvetica-Bold")
        wt = Table([[P(c.get("label", c.get("id")), bold), P(c.get("detail") or "", body)] for c in warns],
                   colWidths=[45 * mm, W - 45 * mm])
        wt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
                                ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#999999"))]))
        story += [P("A warning never stops a clip. It says the results may be less reliable.", small), Spacer(1, 2 * mm), wt]
    else:
        story.append(P("None of the input checks found a problem. All checks are listed after the measures.", small))
    story += [Spacer(1, 4 * mm), P("Headline numbers", h2)]
    cells = []
    for mid in HEADLINE:
        m = next((x for x in measures if x["id"] == mid), None)
        if not m:
            continue
        extra = f", {_num(mv['plateau_total_s'], 1)} s in total" if mid == "plateau_count" and mv.get("plateau_total_s") and m.get("value") else ""
        note = measure_rows.zero_note(m, catalogue)
        cells.append([P(measure_rows.label(m, cat)),
                      [P(measure_rows.fmt_value(m.get("value")), big), P(f"{measure_rows.unit(m, cat)}{extra}", small)] + ([P(note, small)] if note else []),
                      P(STATUS_TEXT.get(m.get("status"), "Not available"), small)])
    if cells:
        ht = Table(cells, colWidths=[70 * mm, 65 * mm, W - 135 * mm])
        ht.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#999999")),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        story.append(ht)
    story += [Spacer(1, 3 * mm),
              P(f"Charts: page {page_of('charts')}. All measures: page {page_of('table')}. The status tags (Available, Exploratory, "
                f"Reference, Not available) are temporary, and the plain-language text is a draft.", small)]

    tp = extras.get("tips")                  # tips job, phase 5 (OD-30): page 1, after the headline numbers
    if tp is not None:
        lab = tp["labels"]
        story += [Spacer(1, 3 * mm), P(TIPS_TITLE, h2), P(f"Exploratory. {tp['note']}", small)]
        if not tp["main"]:
            story.append(P(tp["empty_text"], body))
        cbody = ParagraphStyle("cbody", parent=body, fontSize=9, leading=11.5)
        csmall = ParagraphStyle("csmall", parent=small, fontSize=7.5, leading=9.5)

        def tip_card(c):
            head = f"<b>{escape(c['title'])}</b>" + (f" <font size=8 color='#444444'>({escape(lab['filming'])})</font>" if c["about"] == "filming" else "")
            rows = [R(head, cbody),
                    R(f"<b>{escape(lab['saw'])}:</b> {escape(' '.join(c['saw']))} <font size=7.5 color='#444444'>(at {c['jump_to_s']:.1f} s)</font>", cbody),
                    R(f"<b>{escape(lab['try'])}:</b> {escape(c['try'])}", cbody),
                    P(f"{lab['evidence']}: {c['evidence']['text']}. Exploratory. {lab['limits']}: {c['limits']} "
                      f"(Rule {c['rule_id']}; {', '.join(c['decision_refs'])}; {c['time_range_s'][0]:.1f} to {c['time_range_s'][1]:.1f} s.)", csmall)]
            bt = Table([[rows]], colWidths=[W])
            bt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#777777")), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                                    ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
            return KeepTogether([bt, Spacer(1, 2 * mm)])
        story += [tip_card(c) for c in tp["main"]]
        if tp["more"]:
            story += [P(tp["more_label"], h3)] + [tip_card(c) for c in tp["more"]]

    obs = extras.get("observations")
    if obs and (obs.get("sentences") or obs.get("about")):
        story += [Spacer(1, 6 * mm), CondPageBreak(50 * mm), P(OBS_TITLE, h2),
                  P("Exploratory. The pauses, timed from the start of the clip, and any problem with the input or the body points.", small)]
        for o in obs.get("sentences", []):
            story.append(R(f"{escape(o['text'])} <font size=7.5 color='#444444'>(Exploratory; {escape(', '.join(o['decision_refs']))})</font>", body))
            story += [P(f"\u2022 {it['text']}", body) for it in o.get("items", [])]
        if obs.get("about"):
            story.append(R(f"{escape(obs['about']['text'])} <font size=7.5 color='#444444'>(Exploratory; {escape(', '.join(obs['about']['decision_refs']))})</font>", body))

    # ---------------------------------------------------------------- (2) charts (the "charts" slot)
    story += [PageBreak(), Anchor("charts"), P("Charts", h2)]
    if frames and frames["t"]:
        pl = extras.get("pauses")               # tips job, phase 1 (OD-34): the one pause list for bands, caption, table, text
        plist = pl["pauses"] if pl and pl.get("status") == "ok" else None
        n_p = len(plist) if plist is not None else None
        d1, pruns = pdf_charts.hip_speed_chart(frames, fps, duration, W, 72 * mm, plist)
        bands = ("Hatched, numbered bands are pauses of 3 s or more" if n_p is None else
                 "There are no pauses of 3 s or more" if n_p == 0 else
                 f"The {n_p} hatched, numbered band{'s are the' if n_p != 1 else ' is the'} {n_p} pause{'s' if n_p != 1 else ''} of 3 s or more (Table 1)")
        fig = [P("Hip speed over time", h3), d1, pdf_charts.hip_speed_legend(W),
               R(f"<b>Figure 1.</b> How fast the point between your hips moved, in torso lengths per second, over the "
                 f"clip. {bands}. Data table: page {page_of('data')}.", caption),
               P(_summary_speed(mv, n_p), body)]
        story += [KeepTogether(fig), Spacer(1, 4 * mm)]
        if plist:
            prow = [["Pause", "Start (s)", "End (s)", "Length (s)"]] + [[str(p["n"]), f"{p['start_s']:.1f}", f"{p['end_s']:.1f}", f"{p['duration_s']:.1f}"] for p in plist]
            pt = Table(prow, colWidths=[25 * mm, 30 * mm, 30 * mm, 30 * mm], repeatRows=1, hAlign="LEFT")
            pt.setStyle(TableStyle(line_style + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
            story += [KeepTogether([P(f"Table 1. The {n_p} pause{'s' if n_p != 1 else ''} of 3 s or more (Figure 1)", h3), pt]), Spacer(1, 8 * mm)]
        d2 = pdf_charts.timeline_chart(frames, fps, duration, W, names)
        story += [KeepTogether([P("Timeline", h3), d2,
                                R(f"<b>Figure 2.</b> What the app judged your hips and your hands or feet were doing: one lane for each "
                                  f"kind of moment, and a bar each time the clip was in it. Moving means moving more than usual for "
                                  f"this clip. {_calmer_line(catalogue)}The lane names are a draft. Data table: page {page_of('data')}.", caption),
                                P(_summary_states(mv, names), body)])]
    else:
        story.append(P("Charts not available: this clip has no saved frame data.", body))

    # ---------------------------------------------------------------- (3) full table and checks
    story += [PageBreak(), Anchor("table"), P("All measures", h2)]
    rows, heads = [["Measure", "Value", "Unit", "Status"]], []
    for g in measure_rows.grouped(measures, catalogue):
        if g["group"]:
            heads.append(len(rows))
            rows.append([P(g["group"]["title"], h3), "", "", ""])
        for r in g["rows"]:
            m = r["m"]
            notes = [n for n in [measure_rows.zero_note(m, catalogue), *measure_rows.also_lines(r, catalogue)] if n]
            rows.append([[P(measure_rows.label(m, cat))] + [P(n, small) for n in notes], measure_rows.fmt_value(m.get("value")),
                         P(measure_rows.unit(m, cat), small), STATUS_TEXT.get(m.get("status"), "Not available")])
    t = Table(rows, colWidths=[72 * mm, 24 * mm, 46 * mm, W - 142 * mm], repeatRows=1)
    t.setStyle(TableStyle(line_style + [("ALIGN", (1, 1), (1, -1), "RIGHT")] + [("SPAN", (0, i), (-1, i)) for i in heads]))
    story += [t, Spacer(1, 4 * mm), CondPageBreak(50 * mm), P("Input checks", h2),
              P(f"{len(warns)} warning{'s' if len(warns) != 1 else ''}. None of the checks stops a clip.")]
    rows = [["Check", "Result", "Detail"]] + [[P(c.get("label", c.get("id"))), CHECK_TEXT.get(c.get("result"), "Unknown"),
                                               P(c.get("detail") or "Not available", small)]
                                              for c in sorted(checks, key=lambda c: c.get("result") != "warn")]
    t = Table(rows, colWidths=[38 * mm, 22 * mm, W - 60 * mm], repeatRows=1)
    t.setStyle(TableStyle(line_style))
    story.append(t)
    rel = extras.get("reliability")             # job 3, phase 4: counts and seconds only (OD-27)
    if rel:
        rows = [["Body part", "Seen", "Filled across a gap", "Not estimated"]]
        rows += [[g["name"]] + [f"{g['seconds'][k]:.1f} s ({g['frames'][k]} frames)" for k in ("seen", "filled", "not_estimated")]
                 for g in rel["groups"]]
        t = Table(rows, colWidths=[34 * mm, (W - 34 * mm) / 3, (W - 34 * mm) / 3, (W - 34 * mm) / 3], repeatRows=1)
        t.setStyle(TableStyle(line_style + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
        story += [Spacer(1, 4 * mm), CondPageBreak(60 * mm), P("Body points seen", h2),
                  P(f"How much of the {rel['duration_s']:.1f} s each body part was seen, filled across a gap (estimated), or not "
                    f"estimated. Counts only; the warnings above may explain gaps.", small),
                  *[P(x, small) for x in rel["explanation"]], Spacer(1, 2 * mm), t]

    # ---------------------------------------------------------------- (4) what each measure means
    story += [PageBreak(), P("What each measure means", h2)]
    if catalogue.get("draft"):
        story.append(P("This text is a draft.", ParagraphStyle("small_kwn", parent=small, keepWithNext=1)))
    h4 = ParagraphStyle("h4", parent=body, fontName="Helvetica-Bold", keepWithNext=1, spaceBefore=4)
    for g in measure_rows.grouped(measures, catalogue):
        grp = g["group"]
        if grp:
            story.append(P(grp["title"], h3))
            story += [P(f"{e['text']} ({', '.join(e['refs'])})") for e in grp["explanation"]]
        for r in g["rows"]:
            m = r["m"]
            c = cat.get(m["id"])
            if not c:
                continue
            refs = ", ".join(sorted(set((c.get("decision_refs") or []) + [x for a in r["also"] for x in (cat.get(a["id"], {}).get("decision_refs") or [])])))
            parts = [P(c["label"], h4), P(c.get("what_it_is", ""))]
            if not grp:
                parts += [P(c.get("why_you_might_care", "")), P("Cannot say: " + c.get("cannot_say", ""))]
            parts.append(P(f"Status: {STATUS_TEXT.get(m.get('status'), 'Not available')}. Decisions: {refs}.", small))
            story.append(KeepTogether(parts))
    for sid, title in SLOTS[1:]:          # written evaluation: only when given
        if slots.get(sid):
            story += [P(title, h2), *slots[sid]]

    # ---------------------------------------------------------------- (5) method and limits
    story += [CondPageBreak(60 * mm), P("Method and limits", h2)] + [P(x) for x in METHOD_NOTE]
    if used:
        story.append(P(f"Settings used for this clip: sex {used.get('sex')}, pose settings {used.get('preset')}, moving cut-off "
                       f"{used.get('threshold_z')}, shortest kind of moment {used.get('min_state_duration_s')} s. "
                       f"Decisions: {', '.join(used.get('decisions') or [])}.", small))

    # ---------------------------------------------------------------- (6) appendix: chart data
    story += [PageBreak(), Anchor("data"), P("Chart data", h2),
              P("The data behind each chart, in 5 s bins. Hip speed: the middle (median), lowest and highest value of the frames in "
                "the bin that have a hip speed, in torso lengths per second, and the seconds of the bin inside a pause. Timeline: the "
                "seconds of the bin in each kind of moment.", small)]
    if frames and frames["t"]:
        B = pdf_charts.bins(frames, fps, duration)
        rows = [["Time", "Frames with a value", "Middle", "Lowest", "Highest", "In a pause (s)"]]
        rows += [[f"{b['from']:g} to {b['to']:.1f} s", str(b["n_speed"]), _num(b["median"]), _num(b["low"]), _num(b["high"]),
                  _num(b["pause_s"], 1)] for b in B]
        t = Table(rows, colWidths=[30 * mm, 32 * mm, 25 * mm, 25 * mm, 25 * mm, W - 137 * mm], repeatRows=1)
        t.setStyle(TableStyle(line_style + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))     # headers over numbers align right
        story += [P("Table A1. Hip speed over time (Figure 1)", h3), t, Spacer(1, 6 * mm)]
        th = ParagraphStyle("th", parent=small, fontName="Helvetica-Bold", textColor=colors.black, alignment=2)   # right, over numbers
        rows = [["Time"] + [P(names[s], th) for s in pdf_charts.STATE_ORDER]]
        rows += [[f"{b['from']:g} to {b['to']:.1f} s"] + [_num(b["state_s"][s], 1) for s in pdf_charts.STATE_ORDER] for b in B]
        cw = (W - 30 * mm) / 5
        t = Table(rows, colWidths=[30 * mm] + [cw] * 5, repeatRows=1)
        t.setStyle(TableStyle(line_style + [("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, 0), "BOTTOM")]))
        story += [P("Table A2. Timeline: seconds in each kind of moment (Figure 2)", h3), t]
    else:
        story.append(P("Not available: this clip has no saved frame data.", body))

    # ---------------------------------------------------------------- footer and build
    ver = version.info()
    made = ((clip.get("software") or {}).get("git_commit")) or "Not available"
    foot = [f"ClimbAnalytics app {ver['app_version']}, code {ver['git_commit'] or 'Not available'}, data contract {ver['contract_version']}.",
            f"This clip was processed with pose settings {used.get('preset') or 'Not available'}, code {made}."]

    def footer(canvas, doc_):        # two lines at the left, the page number at the right: they never meet
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#444444"))
        canvas.drawString(20 * mm, 11.5 * mm, foot[0])
        canvas.drawString(20 * mm, 8 * mm, foot[1])
        canvas.drawRightString(A4[0] - 20 * mm, 11.5 * mm, f"Page {doc_.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(target, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title=f"ClimbAnalytics report: {clip.get('original_filename') or clip.get('id')}",
                            author="ClimbAnalytics local app", subject="Clip report (draft text, exploratory measures)", lang="en-GB")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def build_for_clip(clip_dir: Path, slots: dict | None = None) -> Path:
    clip_dir = Path(clip_dir)
    clip = paths.load_json(clip_dir / "clip.json")
    checks = paths.load_json(clip_dir / "checks.json") if (clip_dir / "checks.json").exists() else []
    measures = paths.load_json(clip_dir / "measures.json")["measures"]
    catalogue = paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")
    g = paths.CONFIG_DIR / "glossary.json"
    if g.exists():
        catalogue["glossary"] = paths.load_json(g)
    frames = pdf_charts.read_frames(clip_dir / "frames.csv")
    extras = {}
    if (clip_dir / "frames.csv").exists():                  # job 3: read-only extras from the same files
        from . import clip_extras, pauses
        extras["reliability"] = clip_extras.reliability_view(clip_dir)
        extras["pauses"] = pauses.pause_list(clip_dir)
        settings = clip_dir.parent.parent / "settings.json"           # the data folder's settings (CONTRACT section 2)
        if not settings.exists() or paths.load_json(settings).get("show_observations", True):
            from . import observations, tips
            extras["observations"] = observations.build(clip_dir)
            extras["tips"] = tips.build(clip_dir, tips.others_for(clip_dir))
    (clip_dir / "exports").mkdir(exist_ok=True)
    return build(clip_dir / "exports" / "report.pdf", clip, checks, measures, catalogue, slots, frames, extras)
