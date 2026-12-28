// How measures are laid out on screen (second overnight run, phase 1): in the catalogue's groups, each with one shared
// explanation; a measure marked 'shown_with' sits in the row of the measure it equals (Average hip speed and Hip distance
// per second are almost exactly the same number; the second value is shown only when it differs at the shown precision); a listed measure whose value is exactly 0 gets the catalogue's zero note.
// Formatting only: nothing here computes a measure. Works with an older catalogue that has no groups (one plain list).
import { entry, catalogueMeta } from './catalogue.js';
import { fmtNum, isMissing } from './format.js';

// rows of one clip's measures: [{ group: {id, title, explanation} | null, rows: [{ m, also: [m2] }] }]
export function groupedRows(measures) {
  const meta = catalogueMeta();
  const byId = new Map(measures.map((m) => [m.id, m]));
  const partner = new Map();       // id -> the measure it is shown with
  for (const m of measures) { const c = entry(m.id); if (c && c.shown_with && byId.has(c.shown_with)) partner.set(m.id, c.shown_with); }
  const rowOf = (m) => ({ m, also: measures.filter((x) => partner.get(x.id) === m.id) });
  const used = new Set();
  const out = [];
  for (const g of (meta && meta.groups) || []) {
    if (g.hidden) { g.measures.forEach((id) => used.add(id)); continue; }   // tips follow-up (OD-41): hidden while it is checked
    const rows = g.measures.map((id) => byId.get(id)).filter((m) => m && !partner.has(m.id)).map(rowOf);
    rows.forEach((r) => { used.add(r.m.id); r.also.forEach((x) => used.add(x.id)); });
    if (rows.length) out.push({ group: g, rows });
  }
  const rest = measures.filter((m) => !used.has(m.id) && !partner.has(m.id)).map(rowOf);
  if (rest.length) out.push({ group: null, rows: rest });
  return out;
}

// measures of a group marked hidden in the catalogue (OD-41: the pause group while it is checked); kept in the data, not shown
export const isHidden = (id) => ((catalogueMeta() || {}).groups || []).some((g) => g.hidden && g.measures.includes(id));

export const label = (m) => (entry(m.id) || m).label;
// ui-tidy-1228 (D-098): on the corrected-window basis a share of the whole clip is a share of that window (as measure_rows.unit)
export const WINDOW_UNIT = ['the whole clip', 'the time between your corrected start and end'];
export const unit = (m) => { const c = entry(m.id); const u = (c && c.unit) || m.unit || ''; return m.basis === 'corrected_window' ? u.replace(...WINDOW_UNIT) : u; };
export const value = (m) => (isMissing(m.value) ? null : `${fmtNum(m.value)}${unit(m) ? ' ' + unit(m) : ''}`);

// "This did not happen in this clip." for a listed measure whose value is exactly 0, else null
export function zeroNote(m) {
  const meta = catalogueMeta();
  if (!meta || !meta.zero_note || m.value !== 0) return null;
  return (meta.zero_note_measures || []).includes(m.id) ? meta.zero_note : null;
}

// For a merged row: the partner's value only when it differs from the row's own at the shown precision, else null
export function alsoText(r) {
  const own = value(r.m);
  const parts = r.also.filter((x) => value(x) !== own).map((x) => `${label(x)}: ${value(x) ?? 'Not available'}`);
  const same = r.also.filter((x) => value(x) === own).map((x) => label(x));
  return { differs: parts, same };
}

// ui-tidy-1228 (D-098): the ONE set of headline numbers of a clip, as GET /clips/{id} gives it in `headline` (the whole clip,
// or the climber's corrected start and end). An older server has no `headline`: the whole-clip measures are the headline.
export function headlineOf(detail) {
  const hl = detail && detail.headline;
  if (hl && Array.isArray(hl.measures)) return hl;
  return { basis: 'whole_clip', corrected_by_you: false, note: null, window: null, measures: (detail && detail.measures) || null };
}
