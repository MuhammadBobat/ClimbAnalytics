"""PDF export of one clip (CONTRACT.md 0.1.5, GET /clips/{id}/export/pdf). Library: reportlab (platypus).

Contents, in order: clip name and dates, input-check warnings, the measure table (plain label, value, unit, status tag
as text), the plain-language text of each measure (app/config/measure_catalogue.json, draft), and the method and limits
note. Two labelled slots, SLOTS, are part of the shell but are left out of the document until their content exists:
(a) the main charts, (b) the written evaluation. No video frame is ever put in the PDF.
Nothing here computes a measure: every number comes from the clip's measures.json and checks.json.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from . import paths

STATUS_TEXT = {"available": "Available", "exploratory": "Exploratory", "reference": "Reference", "not_available": "Not available"}
CHECK_TEXT = {"ok": "Ok", "info": "Info", "warn": "Warning", "unknown": "Unknown"}
# Labelled slots of the shell. A slot is drawn only when build() is given content for it.
SLOTS = [("charts", "Main charts"), ("evaluation", "Written evaluation")]
METHOD_NOTE = [
    "Every speed and position measure assumes a fixed camera, square-on to the wall. Movement towards or away from the wall "
    "is not measured (DECISIONS.md D-008).",
    "Holds, route and contacts are not available in this version.",
    "Behaviour interpretation and written feedback are not built. This report shows measures only.",
    "Every measure carries a status tag. Exploratory means it rests on a decision that is still proposed, not validated.",
    "The plain-language text is a draft. The author will edit it.",
]


def _fmt_value(v, unit) -> str:
    if v is None:
        return "Not available"
    if isinstance(v, float):
        s = f"{v:.3f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{v:,.0f}"
    else:
        s = str(v)
    return s


def _fmt_date(iso: str | None) -> str:
    if not iso:
        return "Not available"
    try:
        d = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return iso
    return d.strftime("%d %b %Y, %H:%M UTC")


def build(out: Path, clip: dict, checks: list[dict], measures: list[dict], catalogue: dict,
          slots: dict | None = None) -> Path:
    """Write the PDF to `out`. `slots` maps a SLOTS id to a list of reportlab flowables; missing or empty = not drawn."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    slots = slots or {}
    cat = {m["id"]: m for m in catalogue.get("measures", [])}
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontName="Helvetica", fontSize=10, leading=14)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=colors.HexColor("#444444"))
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=18, leading=22, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=10, keepWithNext=1)
    h3 = ParagraphStyle("h3", parent=ss["Heading3"], fontName="Helvetica-Bold", fontSize=10.5, leading=13, spaceBefore=6, keepWithNext=1)
    P = lambda t, st=body: Paragraph(escape(str(t)), st)   # noqa: E731

    v = clip.get("video") or {}
    story = [P("ClimbAnalytics clip report", h1), P(clip.get("original_filename") or clip.get("id"), h2),
             P(f"Uploaded {_fmt_date(clip.get('created_at'))}. Report made {datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC')}."),
             P(f"Length {v.get('duration_s', 'Not available')} s, {v.get('n_frames', 'Not available')} frames, "
               f"{v.get('width', '?')} x {v.get('height', '?')} pixels. Clip id {clip.get('id')}."),
             P("Status tags are temporary and the plain-language text is a draft.", small), Spacer(1, 4 * mm)]

    # input checks: warnings first, then the rest; the result is written as a word, not shown by colour only
    story.append(CondPageBreak(50 * mm)); story.append(P("Input checks", h2))   # no heading alone at a page foot
    warns = [c for c in checks if c.get("result") == "warn"]
    story.append(P(f"{len(warns)} warning{'s' if len(warns) != 1 else ''}. None of the checks stops a clip."))
    rows = [["Check", "Result", "Detail"]] + [[P(c.get("label", c.get("id"))), CHECK_TEXT.get(c.get("result"), "Unknown"),
                                               P(c.get("detail") or "Not available", small)]
                                              for c in sorted(checks, key=lambda c: c.get("result") != "warn")]
    t = Table(rows, colWidths=[38 * mm, 22 * mm, 110 * mm], repeatRows=1)
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#999999"))]))
    story += [t, Spacer(1, 4 * mm)]

    # measure table
    story.append(CondPageBreak(50 * mm)); story.append(P("Measures", h2))   # no heading alone at a page foot
    rows = [["Measure", "Value", "Unit", "Status"]]
    for m in measures:
        c = cat.get(m["id"], {})
        rows.append([P(c.get("label") or m.get("label")), _fmt_value(m.get("value"), m.get("unit")),
                     P(m.get("unit") or "", small), STATUS_TEXT.get(m.get("status"), "Not available")])
    t = Table(rows, colWidths=[72 * mm, 24 * mm, 46 * mm, 28 * mm], repeatRows=1)
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9), ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#999999"))]))
    story += [t, Spacer(1, 4 * mm)]

    for sid, title in SLOTS[:1]:          # (a) main charts: only when given
        if slots.get(sid):
            story += [P(title, h2), *slots[sid]]

    # plain-language text
    story.append(CondPageBreak(50 * mm)); story.append(P("What each measure means", h2))   # no heading alone at a page foot
    if catalogue.get("draft"):
        story.append(P("Draft text. The author will edit it.", ParagraphStyle("small_kwn", parent=small, keepWithNext=1)))
    for m in measures:
        c = cat.get(m["id"])
        if not c:
            continue
        refs = ", ".join(c.get("decision_refs") or [])
        story.append(KeepTogether([P(c["label"], h3), P(c.get("what_it_is", "")), P(c.get("why_you_might_care", "")),
                                   P("Cannot say: " + c.get("cannot_say", "")),
                                   P(f"Status: {STATUS_TEXT.get(m.get('status'), 'Not available')}. Decisions: {refs}.", small)]))

    for sid, title in SLOTS[1:]:          # (b) written evaluation: only when given
        if slots.get(sid):
            story += [P(title, h2), *slots[sid]]

    story.append(CondPageBreak(50 * mm)); story.append(P("Method and limits", h2))   # no heading alone at a page foot
    story += [P(x) for x in METHOD_NOTE]
    used = clip.get("settings_used") or {}
    if used:
        story.append(P(f"Settings used: sex {used.get('sex')}, pose preset {used.get('preset')}, threshold z {used.get('threshold_z')}, "
                       f"minimum state duration {used.get('min_state_duration_s')} s. Decisions: {', '.join(used.get('decisions') or [])}.", small))

    out = Path(out)
    tmp = out.with_name(out.name + ".tmp")
    doc = SimpleDocTemplate(str(tmp), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title=f"ClimbAnalytics report: {clip.get('original_filename') or clip.get('id')}",
                            author="ClimbAnalytics local app", subject="Clip report (draft text, exploratory measures)", lang="en-GB")
    doc.build(story)
    tmp.replace(out)
    return out


def build_for_clip(clip_dir: Path, slots: dict | None = None) -> Path:
    clip_dir = Path(clip_dir)
    clip = paths.load_json(clip_dir / "clip.json")
    checks = paths.load_json(clip_dir / "checks.json") if (clip_dir / "checks.json").exists() else []
    measures = paths.load_json(clip_dir / "measures.json")["measures"]
    catalogue = paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")
    (clip_dir / "exports").mkdir(exist_ok=True)
    return build(clip_dir / "exports" / "report.pdf", clip, checks, measures, catalogue, slots)
