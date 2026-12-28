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

from . import headline, measure_rows, paths, pdf_charts, version

# ui-tidy-1228 (D-099): one status note per section states the default; a row names its status only where it differs
DEFAULT_STATUS = "exploratory"
STATUS_NOTE = ("Everything here is exploratory: these measures have not been validated. The status of each measure is "
               "listed on the Method page of the app.")
STATUS_TEXT = {"available": "Available", "exploratory": "Exploratory", "reference": "Reference", "not_available": "Not available"}
CHECK_TEXT = {"ok": "Ok", "info": "Info", "warn": "Warning", "unknown": "Unknown"}
# Labelled slots of the shell. "charts" is now always drawn (phase 2); "evaluation" only when content is passed.
SLOTS = [("charts", "Main charts"), ("evaluation", "Written evaluation")]
TIPS_TITLE = "Things to try"                  # tips job, phase 5 (OD-30): page 1, after the headline numbers, same switch
HEADLINE = ["pelvis_speed_median", "state_share_unknown"]      # front page (OD-19); the pause count left out (OD-41)
METHOD_NOTE = [
    "Every speed and position measure assumes a fixed camera, square-on to the wall. Movement towards or away from the wall "
    "is not measured (DECISIONS.md D-008).",
    "Holds, route and contacts are not available in this version.",
    "Things to try (when switched on in Settings) are rule-based ideas to test, each with what the app measured, its "
    "evidence and its limits. They are exploratory and have not been checked for this app.",
    "The pause measure is being checked, so this report shows no pauses. The spans in which the hips stayed still are kept "
    "in the CSV export as hips_still_spans.",
    "The draft climb window (start and three possible ends, from the body points only) is not used here. The measures use "
    "the whole clip, or your corrected start and end when you saved one (marked with an asterisk on page 1). The charts "
    "always show the whole clip; a corrected start and end is shaded.",
    "Everything in this report is exploratory unless a row says otherwise: exploratory means a measure rests on a decision "
    "that is still proposed, not validated. The status of every measure is kept in the app's data and on its Method page.",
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


def _differs(m: dict, pre: str = "", post: str = "") -> str:
    """The status of a row only where it is not the default (D-099); '' otherwise. Nothing is hidden from the data."""
    st = m.get("status")
    return "" if st == DEFAULT_STATUS else f"{pre}{STATUS_TEXT.get(st, 'Not available')}{post}"


def _shade(hl: dict | None, duration: float) -> tuple[float, float] | None:
    """(start, end) in seconds of the corrected window for the charts, or None (D-098 item 7)."""
    if not hl or not hl.get("corrected_by_you") or not hl.get("window"):
        return None
    w = hl["window"]
    return (w["start_s"] or 0.0, duration if w["end_s"] is None else w["end_s"])


def _state_names(catalogue: dict) -> dict[str, str]:
    g = catalogue.get("glossary") or {}
    names = {s["id"]: s["name"] for s in g.get("states", [])}
    return {s: names.get(s, s.replace("_", " ").capitalize()) for s in pdf_charts.STATE_ORDER}


def _calmer_line(catalogue: dict) -> str:
    """The glossary's one plain line for the 'Calmer moments' lane (job 3, phase 1), followed by a space; '' if absent."""
    g = catalogue.get("glossary") or {}
    line = next((s.get("means") for s in g.get("states", []) if s.get("id") == "immobility"), None)
    return f"{line} " if line else ""


def _summary_speed(mv: dict, star: str = "") -> str:
    med, p90 = mv.get("pelvis_speed_median"), mv.get("pelvis_speed_p90")
    if med is None:
        return "There are no hip speed values in this clip, so the chart is empty."
    where = " between your corrected start and end" if star else ""
    return (f"The typical hip speed{where} was {_num(med)} torso lengths per second. One measured moment in ten was faster "
            f"than {_num(p90)}.{star}")


def _summary_states(mv: dict, names: dict, star: str = "") -> str:
    shares = {s: mv.get(f"state_share_{s}") for s in pdf_charts.STATE_ORDER[:4]}
    known = {s: v for s, v in shares.items() if v is not None}
    unk = mv.get("state_share_unknown")
    if not known:
        return "The app could not judge any part of this clip, so only the last lane has bars."
    top = max(known, key=known.get)
    where = "your corrected start and end" if star else "the whole clip"
    return (f"Of the judged moments, the largest share was '{names[top]}' ({_pct(known[top])}); "
            f"the app could not judge {_pct(unk or 0)} of {where}.{star}")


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
    hl = extras.get("headline")              # ui-tidy-1228 (D-098): ONE set of headline numbers, on the basis headline.py picks
    if hl is not None:
        measures = hl["measures"]
    corrected = bool(hl and hl.get("corrected_by_you"))
    star = " *" if corrected else ""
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
    # tips follow-up, items 1 and 2 (OD-38, OD-39): filming and data-quality problems are warnings, here at the top only:
    # the input checks that warned, then the body points that were not seen for a long time in a row
    warns = [c for c in checks if c.get("result") == "warn"]
    warns_top = warns + list((extras.get("reliability") or {}).get("body_warnings") or [])
    story = [P("Clip report", h1), P(clip.get("original_filename") or clip.get("id"), h2)]
    facts = [["Length", _secs(v.get("duration_s"))],
             ["Frames", f"{v.get('n_frames', 'Not available')} at {_num(v.get('fps'), 2)} per second"],
             ["Picture size", f"{v.get('width', '?')} x {v.get('height', '?')} pixels (upright)"],
             ["Uploaded", _fmt_date(clip.get("created_at"))],
             ["Report made", datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")]]
    t = Table(facts, colWidths=[35 * mm, W - 35 * mm])
    t.setStyle(TableStyle([("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5), ("FONT", (1, 0), (1, -1), "Helvetica", 9.5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    story += [t]
    story += [Spacer(1, 5 * mm), P(f"Warnings: {len(warns_top)}" if warns_top else "Warnings: none", h2)]
    if warns_top:
        bold = ParagraphStyle("wb", parent=body, fontName="Helvetica-Bold")
        wt = Table([[P(c.get("label", c.get("id")), bold), P(c.get("detail") or "", body)] for c in warns_top],
                   colWidths=[45 * mm, W - 45 * mm])
        wt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
                                ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#999999"))]))
        story += [P("A warning never stops a clip. It says the results may be less reliable.", small), Spacer(1, 2 * mm), wt]
    else:
        story.append(P("None of the input checks found a problem, and every body point was seen well enough. All checks are listed after the measures.", small))
    story += [Spacer(1, 4 * mm), P(f"Headline numbers{star}", h2)]
    if corrected:                              # one "Corrected by you" label for the block, and the basis line once
        story += [P(headline.LABEL, ParagraphStyle("lab", parent=small, fontName="Helvetica-Bold", textColor=colors.black)),
                  P(hl["note"], body)]
    elif hl and hl.get("unavailable_reason"):
        story.append(P(hl["unavailable_reason"], small))
    story.append(P(STATUS_NOTE, small))
    cells = []
    for mid in HEADLINE:
        m = next((x for x in measures if x["id"] == mid), None)
        if not m:
            continue
        extra = ""
        note = measure_rows.zero_note(m, catalogue)
        cells.append([P(measure_rows.label(m, cat)),
                      [P(measure_rows.fmt_value(m.get("value")), big), P(f"{measure_rows.unit(m, cat)}{extra}", small)] + ([P(note, small)] if note else []),
                      P(_differs(m), small)])
    if cells:
        ht = Table(cells, colWidths=[70 * mm, 65 * mm, W - 135 * mm])
        ht.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#999999")),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        story.append(ht)
    story += [Spacer(1, 3 * mm),
              P(f"Charts: page {page_of('charts')}. All measures: page {page_of('table')}. The plain-language text is a draft.", small)]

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

    # ---------------------------------------------------------------- (2) charts (the "charts" slot)
    story += [PageBreak(), Anchor("charts"), P("Charts", h2)]
    if frames and frames["t"]:
        # tips follow-up, item 4 (OD-41): no pause band, caption, table or sentence while the pause measure is checked
        shade = _shade(hl, duration)          # D-098 item 7: the whole clip, with the corrected window shaded
        d1, _ = pdf_charts.hip_speed_chart(frames, fps, duration, W, 72 * mm, [], shade=shade)
        shaded = " The shaded part is your corrected start and end." if shade else ""
        fig = [P("Hip speed over time", h3), d1, pdf_charts.hip_speed_legend(W, pauses=False, shade=bool(shade)),
               R(f"<b>Figure 1.</b> How fast the point between your hips moved, in torso lengths per second, over the "
                 f"whole clip.{shaded} Data table: page {page_of('data')}.", caption),
               P(_summary_speed(mv, star), body)]
        story += [KeepTogether(fig), Spacer(1, 4 * mm)]
        d2 = pdf_charts.timeline_chart(frames, fps, duration, W, names, shade=shade)
        story += [KeepTogether([P("Timeline", h3), d2,
                                R(f"<b>Figure 2.</b> What the app judged your hips and your hands or feet were doing: one lane for each "
                                  f"kind of moment, and a bar each time the clip was in it. Moving means moving more than usual for "
                                  f"this clip. {_calmer_line(catalogue)}{'Your corrected start and end are marked with dashed lines. ' if shade else ''}"
                                  f"The lane names are a draft. Data table: page {page_of('data')}.", caption),
                                P(_summary_states(mv, names, star), body)])]
    else:
        story.append(P("Charts not available: this clip has no saved frame data.", body))

    # ---------------------------------------------------------------- (3) full table and checks
    story += [PageBreak(), Anchor("table"), P(f"All measures{star}", h2)]
    if corrected:
        story.append(P(f"{hl['note']}, as on page 1. The pause measures are not recalculated and stay hidden.", small))
    story.append(P(STATUS_NOTE + " A row names its status only where it is not exploratory.", small))
    rows, heads = [["Measure", "Value", "Unit"]], []
    for g in measure_rows.grouped(measures, catalogue):
        if g["group"]:
            heads.append(len(rows))
            rows.append([P(g["group"]["title"], h3), "", ""])
        for r in g["rows"]:
            m = r["m"]
            notes = [n for n in [measure_rows.zero_note(m, catalogue), *measure_rows.also_lines(r, catalogue), _differs(m, "Status: ")] if n]
            rows.append([[P(measure_rows.label(m, cat))] + [P(n, small) for n in notes], measure_rows.fmt_value(m.get("value")),
                         P(measure_rows.unit(m, cat), small)])
    t = Table(rows, colWidths=[80 * mm, 26 * mm, W - 106 * mm], repeatRows=1)
    t.setStyle(TableStyle(line_style + [("ALIGN", (1, 1), (1, -1), "RIGHT")] + [("SPAN", (0, i), (-1, i)) for i in heads]))
    story += [t, Spacer(1, 4 * mm), CondPageBreak(50 * mm), P("Input checks", h2),
              P(f"{len(warns)} warning{'s' if len(warns) != 1 else ''}. None of the checks stops a clip.")]
    rows = [["Check", "Result", "Detail"]] + [[P(c.get("label", c.get("id"))), CHECK_TEXT.get(c.get("result"), "Unknown"),
                                               P(c.get("detail") or "Not available", small)]
                                              for c in sorted(checks, key=lambda c: c.get("result") != "warn")]
    t = Table(rows, colWidths=[38 * mm, 22 * mm, W - 60 * mm], repeatRows=1)
    t.setStyle(TableStyle(line_style))
    story.append(t)

    # ---------------------------------------------------------------- (4) what each measure means
    story += [PageBreak(), P("What each measure means", h2), P(STATUS_NOTE, small)]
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
            parts.append(P(f"{_differs(m, 'Status: ', '. ')}Decisions: {refs}.", small))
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
                "the bin that have a hip speed, in torso lengths per second. Timeline: the "
                "seconds of the bin in each kind of moment.", small)]
    if frames and frames["t"]:
        B = pdf_charts.bins(frames, fps, duration)
        rows = [["Time", "Frames with a value", "Middle", "Lowest", "Highest"]]
        rows += [[f"{b['from']:g} to {b['to']:.1f} s", str(b["n_speed"]), _num(b["median"]), _num(b["low"]), _num(b["high"])] for b in B]
        t = Table(rows, colWidths=[30 * mm, 32 * mm, 25 * mm, 25 * mm, W - 112 * mm], repeatRows=1)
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
        from . import clip_extras
        extras["reliability"] = clip_extras.reliability_view(clip_dir)     # for the body-point warnings only (OD-39)
        settings = clip_dir.parent.parent / "settings.json"           # the data folder's settings (CONTRACT section 2)
        if not settings.exists() or paths.load_json(settings).get("show_observations", True):
            from . import tips
            extras["tips"] = tips.build(clip_dir, tips.others_for(clip_dir))
    # job 7 / ui-tidy-1228 (D-098): the headline basis (the climber's start and end only; nothing hold-based)
    extras["headline"] = headline.for_clip(clip_dir, clip, measures)
    (clip_dir / "exports").mkdir(exist_ok=True)
    return build(clip_dir / "exports" / "report.pdf", clip, checks, measures, catalogue, slots, frames, extras)
