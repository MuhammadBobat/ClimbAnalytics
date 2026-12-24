// Clip review: synced player with skeleton and CoM layers, pelvis-speed chart, four-state timeline (all drawn from
// the frames data and linked to video time), measures with status tags, input checks, attempt record, exports.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, data, banner, errorBanner, seg, toggle, btn, legend, confirmDialog, empty } from '../ui.js';
import { statusTag, seriesStatus, pill } from '../tags.js';
import { fmtNum, fmtValue, fmtSeconds, isMissing, NA } from '../format.js';
import { prepare, ranges } from '../frames.js';
import { lineChart, stateTimeline } from '../charts.js';
import { createPlayer } from '../player.js';

const CHECK_TAG = { ok: ['Ok', 'ca-tag--ok'], info: ['Info', 'ca-tag--info'], warn: ['Warning', 'ca-tag--warn'], unknown: ['Unknown', 'ca-tag--off'] };

export const measureRow = (m) => {
  const v = fmtValue(m);
  return h('div', { class: 'mrow', 'data-measure': m.id },
    h('div', null, h('div', null, m.label),
      h('div', { class: 'ca-data muted', 'data-testid': 'value' }, v === null ? NA : v),
      (m.decision_refs || []).length ? h('div', { class: 'ca-label', style: 'margin-top:4px' }, m.decision_refs.join(' \u00b7 ')) : null),
    statusTag(m.status));
};

export function checksPanel(checks) {
  return panel('Input checks', null, ...checks.map((c) => h('div', { class: 'mrow', 'data-check': c.id, 'data-result': c.result },
    h('div', null, h('div', null, c.label), h('div', { class: 'ca-data muted' }, isMissing(c.detail) ? NA : c.detail)),
    (() => { const [t, cls] = CHECK_TAG[c.result] || CHECK_TAG.unknown; return pill(t, cls); })())));
}

export async function render(el, detail, alive, reload) {
  const { clip, checks, measures } = detail;
  const id = clip.id;
  el.replaceChildren(pageHead(clip.original_filename, 'Clip review'));
  const notices = h('div', { class: 'ca-stack', style: 'margin-bottom:24px' });
  el.append(notices);

  let framesData = null, routes = [];
  try { [framesData, routes] = await Promise.all([api.getFrames(id), api.listRoutes().catch(() => [])]); }
  catch (e) { notices.append(errorBanner(e, () => reload && reload())); }
  if (!alive()) return;
  const routeName = (rid) => (routes.find((r) => r.id === rid) || {}).name;
  const F = framesData ? prepare(framesData) : null;
  const cleanups = [];

  // head
  const route = clip.attempt.route_id ? routeName(clip.attempt.route_id) : null;
  el.firstChild.replaceWith(pageHead(`${clip.original_filename} \u00b7 ${route || 'No route'}`, 'Clip review',
    data(`${fmtSeconds(clip.video.duration_s)} \u00b7 ${clip.video.n_frames ?? NA} frames \u00b7 ${fmtNum(clip.video.fps, 2)} fps`, 'muted')));

  // input-check banners (never block)
  for (const c of checks.filter((x) => x.result === 'warn')) notices.append(banner('warn', c.label, c.detail));

  const layers = { skeleton: true, com: true };
  const left = h('div', { style: 'flex:999 1 560px;min-width:0;display:flex;flex-direction:column;gap:24px' });
  const aside = h('aside', { style: 'flex:1 1 340px;min-width:0;display:flex;flex-direction:column;gap:24px' });
  el.append(h('div', { class: 'cols' }, left, aside));

  let player = null, speedChart = null, timeline = null, extraCharts = [];
  if (F && F.n) {
    player = createPlayer({ clip, F, layers, onTime: (t) => { speedChart && speedChart.setCursor(t); timeline && timeline.setCursor(t); } });
    cleanups.push(() => player.destroy());
    const seek = (t) => player.seek(t);
    player.failed.then(() => notices.append(banner('error', 'Video', 'The video could not be played. The charts and measures below still work.')));
    left.append(h('div', null, player.stage, player.controls),
      legend([['Left', 'border-color:var(--viz-left)'], ['Right', 'border-color:var(--viz-right)'], ['Filled across a gap (dotted)', 'border-color:var(--ink);border-top-style:dotted'], ['Centre of mass', 'border-color:var(--ink)']]));

    // pelvis speed
    const speed = F.series('pelvis_speed_torso_per_s');
    const plateau = ranges(Array.from({ length: F.n }, (_, i) => F.get('plateau', i) === 1)).map(([a, b]) => [F.t[a], F.t[Math.min(b + 1, F.n - 1)]]);
    speedChart = lineChart({ series: [{ t: F.t, v: speed, cls: 'v-s1', name: 'this clip' }], tMax: F.duration, yUnit: 'torso lengths/s', bands: plateau, onSeek: seek, label: 'Pelvis speed over time' });
    left.append(panel('Pelvis speed', statusTag(seriesStatus('pelvis_speed', measures)), speedChart.el,
      legend([['This clip', 'border-color:var(--viz-trace-1)'], ['Plateau stop', 'border-color:var(--viz-filled);border-top-width:8px']])));

    // four-state timeline
    const runs = F.runs('state').map((r) => ({ ...r, reason: r.v === 'unknown' ? F.text('state_unknown_reason', r.a) : '' }));
    timeline = stateTimeline({ runs, n: F.n, fps: F.fps, onSeek: seek });
    left.append(panel('Timeline', data(`0 s \u2014 ${fmtNum(F.duration, 1)} s`, 'faint'), timeline.el));
  } else if (framesData) left.append(empty('No frames', 'The clip has no frame data'));

  // layers
  const redraw = () => player && player.refresh();
  const layer = (name, key, avail = true) => h('div', { class: 'ca-layer', 'data-layer-row': key }, h('span', null, name),
    avail ? toggle(name, layers[key], (on) => { layers[key] = on; redraw(); }) : h('span', { class: 'ca-row', style: 'gap:12px' }, statusTag('not_available') || h('span', { class: 'ca-data faint' }, NA), toggle(name, false, () => {}, { disabled: true })));
  aside.append(panel('Layers', null, layer('Skeleton', 'skeleton'), layer('Centre of mass', 'com'), layer('Holds', 'holds', false), layer('Route', 'route', false), layer('Contacts', 'contacts', false)));

  // measures
  if (!measures) aside.append(panel('Measures', null, empty('Not available', 'No measures were written for this clip')));
  else {
    aside.append(panel('Measures', data(String(measures.length), 'faint'), ...measures.map(measureRow)));
    const lines = measures.filter((m) => !isMissing(m.value));
    aside.append(panel('What the clip shows', null, h('div', { style: 'display:flex;flex-direction:column', 'data-testid': 'lines' },
      lines.length ? lines.map((m) => h('div', { class: 'mrow' }, h('span', null, m.label, ' ', h('span', { class: 'ca-data' }, fmtValue(m))), statusTag(m.status))) : h('p', { class: 'muted' }, NA)),
      h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'These lines are the measures above. No text is generated.')));
  }

  aside.append(checksPanel(checks));

  // attempt
  const note = h('input', { class: 'ca-input', placeholder: 'Optional note', value: clip.attempt.note || '', 'aria-label': 'Note', 'data-testid': 'note', maxlength: 2000 });
  const saved = h('span', { class: 'ca-label', 'aria-live': 'polite', 'data-testid': 'saved' });
  const patch = async (p) => { try { await api.patchClip(id, p); saved.textContent = 'Saved'; } catch (e) { saved.textContent = ''; notices.append(errorBanner(e)); } };
  let timer = null;
  note.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => patch({ note: note.value }), 500); });
  note.addEventListener('change', () => { clearTimeout(timer); patch({ note: note.value }); });
  cleanups.push(() => clearTimeout(timer));
  const outcomeSlot = h('div');
  let outcome = clip.attempt.outcome;
  const drawOutcome = () => outcomeSlot.replaceChildren(seg([['topped', 'Topped'], ['not_topped', 'Not topped'], ['not_sure', 'Not sure']], outcome, async (v) => { outcome = v; drawOutcome(); await patch({ outcome: v }); }, { allowClear: true, label: 'Outcome' }));
  drawOutcome();
  const routeSel = h('select', { class: 'ca-select', 'aria-label': 'Route', 'data-testid': 'route-select', onchange: () => patch({ route_id: routeSel.value || null }) },
    h('option', { value: '' }, 'No route'), ...routes.map((r) => h('option', { value: r.id, selected: r.id === clip.attempt.route_id }, r.name)));
  aside.append(panel('This attempt', saved, h('div', { class: 'ca-stack' },
    h('div', { class: 'ca-field' }, label('Outcome'), outcomeSlot), h('div', { class: 'ca-field' }, label('Route'), routeSel), h('div', { class: 'ca-field' }, label('Note'), note))));

  // export
  const exportMsg = h('div', { 'aria-live': 'polite' });
  const exportBtn = (text, kind) => {
    const b = btn(text, { kind: 'ghost', sm: true, testid: `export-${kind}`, onClick: async () => {
      const r = await api.probeExport(id, kind);
      if (r.unavailable) { b.disabled = true; b.append(' ', statusTag('not_available') || h('span', { class: 'ca-data faint' }, NA)); exportMsg.replaceChildren(); return; }
      if (!r.ok) { exportMsg.replaceChildren(banner('error', 'Export failed', `The server answered ${r.status || 'with no reply'}.`)); return; }
      const url = URL.createObjectURL(r.blob); const a = h('a', { href: url, download: `${id}_${kind === 'overlay' ? 'overlay.mp4' : 'report.pdf'}` }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000);
    } });
    return b;
  };
  aside.append(panel('Export', null, h('div', { class: 'ca-row' }, exportBtn('PDF', 'pdf'),
    btn('CSV', { kind: 'ghost', sm: true, href: api.url(`/clips/${id}/export/csv`), download: `${id}_frames.csv`, testid: 'export-csv' }), exportBtn('Overlay video', 'overlay')), exportMsg));

  aside.append(h('div', { class: 'ca-row' },
    clip.attempt.route_id ? btn('See this route', { kind: 'ghost', href: `#/routes/${clip.attempt.route_id}`, testid: 'see-route' }) : null,
    btn('Delete clip', { kind: 'danger', testid: 'delete-clip', onClick: async () => {
      if (!(await confirmDialog({ kicker: 'Delete clip', title: 'Delete this clip?', text: 'The video and its results are removed from this machine. This cannot be undone.' }))) return;
      try { await api.deleteClip(id); location.hash = '#/clips'; } catch (e) { notices.append(errorBanner(e)); } } })));

  return () => cleanups.forEach((f) => f());
}
