// SVG charts drawn from frames data, in the design's v-* styles. Hairline grid, mono axis text, units on axes.
import { h } from './dom.js';
import { STATE_LANES } from './frames.js';

const NS = 600, NH = 200, X0 = 60, X1 = 580, Y0 = 20, Y1 = 170;
const f2 = (v) => (Math.round(v * 100) / 100).toString();

// series: [{t: [..], v: [..|null], cls, style, name}], bands: [[t0, t1]] or [{a, b, n}], yUnit: text. onSeek(t) when the chart is clicked or dragged.
// Tips job, phase 1: a band given as {a, b, n} is a numbered pause from GET /clips/{id}/pauses; it gets its number above the
// plot and an outline, so two pauses that touch stay two bands (one band per pause, the same count as the text).
// markers (job 3, phase 2): [{t, text, dash}] vertical lines with a short label, drawn hidden; showMarkers(on) shows them.
// shade (ui-tidy-1228, D-098 item 7): {a, b} in seconds, the climber's corrected start and end, drawn as a light band with a
// dashed outline; the series still cover the whole clip, and the data table is not changed.
export function lineChart({ series, tMax, yUnit, bands: bandsIn = [], onSeek, label, legendEl = null, markers = [], shade = null }) {
  const nb = bandsIn.map((x) => (Array.isArray(x) ? { a: x[0], b: x[1], n: null } : x));
  const bands = nb.map((x) => [x.a, x.b]);
  const all = series.flatMap((s) => s.v.filter((x) => x !== null));
  const max = all.length ? Math.max(...all) : 1;
  const yMax = max > 0 ? max * 1.05 : 1;
  const sx = (t) => X0 + (t / (tMax || 1)) * (X1 - X0), sy = (v) => Y1 - (v / yMax) * (Y1 - Y0);
  const svg = h('svg:svg', { viewBox: `0 0 ${NS} ${NH}`, class: 'ca-chart', role: 'img', 'aria-label': label || 'Chart', 'data-testid': 'chart' });
  const el = (tag, attrs, text) => { const n = h('svg:' + tag, attrs); if (text !== undefined) n.textContent = text; svg.append(n); return n; };
  for (let k = 0; k <= 3; k++) { const y = Y0 + (k * (Y1 - Y0)) / 3; el('path', { class: 'v-axis', d: `M${X0} ${y}H${X1}` }); el('text', { class: 'v-axt', x: X0 - 8, y: y + 3, 'text-anchor': 'end' }, f2((yMax * (3 - k)) / 3)); }
  el('path', { class: 'v-axis', d: `M${X0} ${Y0}V${Y1}` });
  el('text', { class: 'v-axt', x: X0, y: 11 }, yUnit);
  const step = tMax > 40 ? 10 : tMax > 16 ? 5 : tMax > 8 ? 2 : 1;
  for (let t = 0; t <= tMax + 1e-9; t += step) el('text', { class: 'v-axt', x: sx(t), y: 190, 'text-anchor': 'middle' }, `${t} s`);
  const shadeEl = el('rect', { class: 'v-band', y: Y0, height: Y1 - Y0, stroke: 'var(--ink-muted)', 'stroke-width': 1, 'stroke-dasharray': '4 3', 'data-testid': 'chart-shade' });
  const setShade = (w) => { if (!w) { shadeEl.setAttribute('visibility', 'hidden'); shadeEl.setAttribute('x', X0); shadeEl.setAttribute('width', 0); return; }
    const a = Math.max(0, Math.min(tMax, w.a)), b = Math.max(a, Math.min(tMax, w.b)); shadeEl.setAttribute('visibility', 'visible'); shadeEl.setAttribute('x', sx(a)); shadeEl.setAttribute('width', Math.max(1, sx(b) - sx(a))); };
  setShade(shade);
  for (const x of nb) {
    el('rect', { class: 'v-band', x: sx(x.a), y: Y0, width: Math.max(1, sx(x.b) - sx(x.a)), height: Y1 - Y0, 'data-band': x.n ?? '', ...(x.n ? { stroke: 'var(--ink-muted)', 'stroke-width': 0.75 } : {}) });
    if (x.n) el('text', { class: 'v-axt', x: (sx(x.a) + sx(x.b)) / 2, y: Y1 - 6, 'text-anchor': 'middle', 'data-band-label': x.n }, String(x.n));
  }
  series.forEach((s, k) => {
    let d = '', pen = false;
    s.t.forEach((t, i) => { const v = s.v[i]; if (v === null) { pen = false; return; } d += `${pen ? 'L' : 'M'}${sx(t).toFixed(1)} ${sy(v).toFixed(1)}`; pen = true; });
    el('path', { class: s.cls || 'v-s1', style: s.style || null, d, 'data-series': s.name || String(k) });
  });
  const mk = h('svg:g', { 'data-testid': 'chart-markers', visibility: 'hidden' });
  markers.forEach((m, k) => { const x = sx(Math.max(0, Math.min(tMax, m.t)));
    mk.append(h('svg:path', { d: `M${x.toFixed(1)} ${Y0}V${Y1}`, stroke: 'var(--ink)', 'stroke-width': 1.25, 'stroke-dasharray': m.dash || '4 3', fill: 'none', 'data-marker': m.key }));
    const right = x > X1 - 30;                // near the right edge: label on the left of its line
    const tx = h('svg:text', { class: 'v-axt', x: right ? x - 3 : x + 3, y: Y0 + 10 + (k % 4) * 11, 'text-anchor': right ? 'end' : 'start', 'data-marker-label': m.key }); tx.textContent = m.text; mk.append(tx); });
  svg.append(mk);
  const cursor = el('path', { d: `M${X0} ${Y0}V${Y1}`, stroke: 'var(--ink)', 'stroke-width': 1, fill: 'none', 'data-testid': 'chart-cursor' });
  const setCursor = (t) => { const x = sx(Math.max(0, Math.min(tMax, t))); cursor.setAttribute('d', `M${x.toFixed(1)} ${Y0}V${Y1}`); };
  setCursor(0);
  if (onSeek) {
    const at = (e) => { const r = svg.getBoundingClientRect(); const x = ((e.clientX - r.left) / r.width) * NS; return Math.max(0, Math.min(tMax, ((x - X0) / (X1 - X0)) * tMax)); };
    let down = false;
    svg.addEventListener('pointerdown', (e) => { down = true; svg.setPointerCapture(e.pointerId); onSeek(at(e)); });
    svg.addEventListener('pointermove', (e) => { if (down) onSeek(at(e)); });
    svg.addEventListener('pointerup', () => { down = false; });
    svg.addEventListener('pointercancel', () => { down = false; });
  }
  // the legend (if given) sits right under the chart, then the small Data table button
  return { el: h('div', { class: 'ca-chartwrap' }, svg, legendEl, dataTable(label || 'Chart', () => lineRows(series, tMax, yUnit, bands))), setCursor, setShade,
    showMarkers: (on) => mk.setAttribute('visibility', on ? 'visible' : 'hidden') };
}

// Data-table alternative to a chart (overnight phase 7, WCAG 1.1.1; reference 1 in app/REFERENCES_VERIFIED.md). Second
// overnight run, phase 3: a small, low-emphasis "Data table" button under the chart opens the table below it and closes it
// again. It is a real <button> (keyboard-reachable, focus ring, accessible name "Data table: <chart>", at least 24 x 24 px,
// --ink-muted text at 4.5:1 or more) and is never display:none; only the table is hidden while closed. The table gives
// the chart's data in 5 s bins, as the PDF appendix does (W3C WAI complex images, reference 5).
let dtSeq = 0;
const ICON = () => { const s = h('svg:svg', { viewBox: '0 0 12 12', width: 12, height: 12, 'aria-hidden': 'true', focusable: 'false' });
  s.append(h('svg:path', { d: 'M1.5 1.5h9v9h-9zM1.5 4.5h9M1.5 7.5h9M5 1.5v9', fill: 'none', stroke: 'currentColor', 'stroke-width': 1 })); return s; };
export function dataTable(label, rows) {   // exported for the reliability section (job 3, phase 4)
  const id = `chart-data-${++dtSeq}`;
  const box = h('div', { id, class: 'ca-dt', 'data-testid': 'chart-table', hidden: true });
  const b = h('button', { type: 'button', class: 'ca-dtbtn', 'aria-expanded': 'false', 'aria-controls': id, 'aria-label': `Data table: ${label}`, 'data-testid': 'chart-table-btn' },
    ICON(), h('span', null, 'Data table'));
  b.addEventListener('click', () => {
    const open = b.getAttribute('aria-expanded') !== 'true';
    if (open && !box.firstChild) {
      const { note, head, body, caption } = rows();
      box.append(h('p', { class: 'muted', style: 'margin:8px 0' }, note),
        h('div', { class: 'tbl-wrap' }, h('table', { class: 'ca-table' }, h('caption', { class: 'sr' }, caption || `${label}: data in 5 s bins`), h('thead', null, h('tr', null, head.map((x) => h('th', { scope: 'col' }, x)))),
          h('tbody', null, body.map((r) => h('tr', null, r.map((x, i) => (i === 0 ? h('th', { scope: 'row', class: 'ca-data' }, x) : h('td', { class: 'ca-data' }, x)))))))));
    }
    box.hidden = !open;
    b.setAttribute('aria-expanded', String(open));
  });
  return h('div', { class: 'ca-dtwrap' }, b, box);
}

// 5 s bins: [from, to] with the last bin shorter; the same bins as the PDF appendix (pdf_charts.bins)
const BIN = 5;
const binsOf = (tMax) => { const n = Math.max(1, Math.ceil(tMax / BIN - 1e-9)); return Array.from({ length: n }, (_, k) => [k * BIN, Math.min(tMax, (k + 1) * BIN)]); };
const binLabel = ([a, z]) => `${a} to ${z.toFixed(1)} s`;
const median = (xs) => { const s = [...xs].sort((p, q) => p - q); const n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const inBin = (t, [a, z], last) => t >= a && (t < z || (last && t <= z + 1e-9));
// Line chart table: one series -> frames with a value, middle (median), lowest, highest [, seconds in a pause];
// several series -> the middle value of each. Describes the plotted values only; not a new measure.
function lineRows(series, tMax, yUnit, bands = []) {
  const B = binsOf(tMax);
  const vals = (s, bin, k) => s.t.map((t, i) => (inBin(t, bin, k === B.length - 1) ? s.v[i] : null)).filter((v) => v !== null);
  const cell = (v) => (v === null || v === undefined ? 'No value' : f2(v));
  if (series.length === 1) {
    const s = series[0];
    const head = ['Time', 'Frames with a value', 'Middle', 'Lowest', 'Highest', ...(bands.length ? ['In a pause (s)'] : [])];
    const body = B.map((bin, k) => { const v = vals(s, bin, k);
      const pause = bands.reduce((acc, [a, z]) => acc + Math.max(0, Math.min(z, bin[1]) - Math.max(a, bin[0])), 0);
      return [binLabel(bin), String(v.length), cell(v.length ? median(v) : null), cell(v.length ? Math.min(...v) : null), cell(v.length ? Math.max(...v) : null), ...(bands.length ? [(Math.round(pause * 10) / 10).toString()] : [])]; });
    return { note: `In 5 s bins: the middle (median), lowest and highest value of the frames in each bin, in ${yUnit}${bands.length ? ', and the seconds of the bin inside a pause' : ''}.`, head, body };
  }
  return { note: `In 5 s bins: the middle (median) value of each series, in ${yUnit}.`, head: ['Time', ...series.map((s, k) => s.name || `Series ${k + 1}`)],
    body: B.map((bin, k) => [binLabel(bin), ...series.map((s) => { const v = vals(s, bin, k); return cell(v.length ? median(v) : null); })]) };
}

// The four-state timeline: one lane per state, "unknown" hollow. Clicking a lane seeks the video.
// shade (ui-tidy-1228): {a, b} in seconds, the corrected start and end, as a light band with dashed edges across every lane
export function stateTimeline({ runs, n, fps, onSeek, calmerLine = '', shade = null }) {
  const root = h('div', { 'data-testid': 'timeline', role: 'group', 'aria-label': 'Four-state timeline' });
  const heads = [], shades = [];
  for (const [key, name] of STATE_LANES) {
    const bar = h('div', { class: 'lane__bar', 'data-lane': key });
    for (const r of runs.filter((x) => x.v === key || (key === 'unknown' && !STATE_LANES.some(([k]) => k === x.v)))) {
      bar.append(h('i', { class: key === 'unknown' ? 'unk' : null, style: { left: `${(r.a / n) * 100}%`, width: `${((r.b - r.a + 1) / n) * 100}%` }, 'data-run': `${r.a}-${r.b}`, title: r.reason || null }));
    }
    const sh = h('b', { 'data-testid': 'timeline-shade', 'aria-hidden': 'true', style: { position: 'absolute', top: '-3px', bottom: '-3px', borderLeft: '1px dashed var(--ink)', borderRight: '1px dashed var(--ink)', pointerEvents: 'none' } });
    bar.append(sh); shades.push(sh);
    const head = h('span', { class: 'lane__head' }); bar.append(head); heads.push(head);
    const at = (e) => { const r = bar.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (n / fps); };
    let down = false;
    bar.addEventListener('pointerdown', (e) => { down = true; bar.setPointerCapture(e.pointerId); onSeek(at(e)); });
    bar.addEventListener('pointermove', (e) => { if (down) onSeek(at(e)); });
    bar.addEventListener('pointerup', () => { down = false; });
    root.append(h('div', { class: 'lane' }, h('span', { class: 'ca-label' }, name), bar));
  }
  // table: seconds of each 5 s bin in each kind of moment (as the PDF appendix, Table A2)
  const tMax = n / fps;
  const wrap = h('div', null, root, dataTable('Timeline', () => {
    const B = binsOf(tMax);
    const secs = (bin, key) => runs.reduce((acc, r) => { const v = STATE_LANES.some(([k]) => k === r.v) ? r.v : 'unknown'; if (v !== key) return acc;
      return acc + Math.max(0, Math.min((r.b + 1) / fps, bin[1]) - Math.max(r.a / fps, bin[0])); }, 0);
    return { note: `In 5 s bins: the seconds of each bin in each kind of moment. Moving means moving more than usual for this clip.${calmerLine ? ' ' + calmerLine : ''}`,
      head: ['Time', ...STATE_LANES.map(([, name]) => name)], body: B.map((bin) => [binLabel(bin), ...STATE_LANES.map(([k]) => (Math.round(secs(bin, k) * 10) / 10).toString())]) };
  }));
  const T = n / fps || 1;
  const setShade = (w) => shades.forEach((sh) => { sh.hidden = !w; if (w) { const a = Math.max(0, Math.min(T, w.a)), b = Math.max(a, Math.min(T, w.b)); sh.style.left = `${(a / T) * 100}%`; sh.style.width = `${((b - a) / T) * 100}%`; } });
  setShade(shade);
  return { el: wrap, setShade, setCursor: (t) => heads.forEach((hd) => { hd.style.left = `${Math.max(0, Math.min(1, t / (n / fps))) * 100}%`; }) };
}
