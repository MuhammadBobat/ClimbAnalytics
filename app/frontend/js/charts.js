// SVG charts drawn from frames data, in the design's v-* styles. Hairline grid, mono axis text, units on axes.
import { h } from './dom.js';
import { STATE_LANES } from './frames.js';

const NS = 600, NH = 200, X0 = 60, X1 = 580, Y0 = 20, Y1 = 170;
const f2 = (v) => (Math.round(v * 100) / 100).toString();

// series: [{t: [..], v: [..|null], cls, style, name}], bands: [[t0, t1]], yUnit: text. onSeek(t) when the chart is clicked or dragged.
export function lineChart({ series, tMax, yUnit, bands = [], onSeek, label }) {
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
  for (const [a, b] of bands) el('rect', { class: 'v-band', x: sx(a), y: Y0, width: Math.max(1, sx(b) - sx(a)), height: Y1 - Y0 });
  series.forEach((s, k) => {
    let d = '', pen = false;
    s.t.forEach((t, i) => { const v = s.v[i]; if (v === null) { pen = false; return; } d += `${pen ? 'L' : 'M'}${sx(t).toFixed(1)} ${sy(v).toFixed(1)}`; pen = true; });
    el('path', { class: s.cls || 'v-s1', style: s.style || null, d, 'data-series': s.name || String(k) });
  });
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
  return { el: svg, setCursor };
}

// The four-state timeline: one lane per state, "unknown" hollow. Clicking a lane seeks the video.
export function stateTimeline({ runs, n, fps, onSeek }) {
  const root = h('div', { 'data-testid': 'timeline', role: 'group', 'aria-label': 'Four-state timeline' });
  const heads = [];
  for (const [key, name] of STATE_LANES) {
    const bar = h('div', { class: 'lane__bar', 'data-lane': key });
    for (const r of runs.filter((x) => x.v === key || (key === 'unknown' && !STATE_LANES.some(([k]) => k === x.v)))) {
      bar.append(h('i', { class: key === 'unknown' ? 'unk' : null, style: { left: `${(r.a / n) * 100}%`, width: `${((r.b - r.a + 1) / n) * 100}%` }, 'data-run': `${r.a}-${r.b}`, title: r.reason || null }));
    }
    const head = h('span', { class: 'lane__head' }); bar.append(head); heads.push(head);
    const at = (e) => { const r = bar.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (n / fps); };
    let down = false;
    bar.addEventListener('pointerdown', (e) => { down = true; bar.setPointerCapture(e.pointerId); onSeek(at(e)); });
    bar.addEventListener('pointermove', (e) => { if (down) onSeek(at(e)); });
    bar.addEventListener('pointerup', () => { down = false; });
    root.append(h('div', { class: 'lane' }, h('span', { class: 'ca-label' }, name), bar));
  }
  return { el: root, setCursor: (t) => heads.forEach((hd) => { hd.style.left = `${Math.max(0, Math.min(1, t / (n / fps))) * 100}%`; }) };
}
