// Clip review: synced player with skeleton and CoM layers, pelvis-speed chart, four-state timeline (all drawn from
// the frames data and linked to video time), measures with status tags, input checks, attempt record, exports.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, data, banner, errorBanner, seg, toggle, btn, legend, confirmDialog, empty } from '../ui.js';
import { statusTag, itemTag, statusNote, seriesStatus, pill } from '../tags.js';
import { fmtNum, fmtValue, fmtSeconds, isMissing, NA } from '../format.js';
import { prepare } from '../frames.js';
import { lineChart, stateTimeline } from '../charts.js';
import { createPlayer } from '../player.js';
import { loadCatalogue, entry, stateMeaning } from '../catalogue.js';
import { groupedRows, zeroNote, alsoText, headlineOf, label as mLabel, value as mValue } from '../measures.js';
import { movesTab, correctionsPanel, corrPill, HOLD_STATUS_LINE } from './moves.js';

const CHECK_TAG = { ok: ['Ok', 'ca-tag--ok'], info: ['Info', 'ca-tag--info'], warn: ['Warning', 'ca-tag--warn'], unknown: ['Unknown', 'ca-tag--off'] };

// A measure row: the plain label from the catalogue (0.1.4), the value, and a "What is this?" disclosure with the three
// plain sentences. Call loadCatalogue() before drawing rows; without it the row uses the clip's own label.
// Second overnight run: a row can carry the measures shown with it (r.also, the same number), and a value of exactly 0
// on a listed measure gets the zero note ("This did not happen in this clip.").
// Job 3, phase 2: `win` = { label, text } adds the value inside the chosen draft climb window under the whole-clip value.
// Job 7: `win` may be a list. ui-tidy-1228 (D-098, D-099): the row's value is the headline value (the whole clip, or the
// climber's corrected start and end); the basis is marked once per block, not per row, and the row carries a status tag
// only where its status is not the default (the block's status note says the default).
export const measureRow = (m, also = [], win = null) => {
  const wins = (Array.isArray(win) ? win : [win]).filter(Boolean);
  const v = mValue(m);
  const c = entry(m.id);
  const r = { m, also };
  const { differs, same } = alsoText(r);
  const zero = zeroNote(m);
  const explain = c ? h('details', { class: 'ca-details', 'data-testid': 'explain' }, h('summary', { class: 'ca-label' }, 'What is this?'),
    h('p', { 'data-field': 'what_it_is' }, c.what_it_is), h('p', { 'data-field': 'why_you_might_care' }, c.why_you_might_care),
    h('p', { class: 'muted', 'data-field': 'cannot_say' }, h('strong', null, 'Cannot say: '), c.cannot_say)) : null;
  const refs = [...new Set([...(m.decision_refs || []), ...also.flatMap((x) => x.decision_refs || [])])];
  return h('div', { class: 'mrow', 'data-measure': m.id, 'data-also': also.map((x) => x.id).join(' ') || null },
    h('div', { style: 'min-width:0' }, h('div', null, mLabel(m)),
      h('div', { class: 'ca-data muted', 'data-testid': 'value' }, wins.length ? (m.basis === 'corrected_window' ? 'Your start and end: ' : 'Whole clip: ') : null, v === null ? NA : v),
      ...wins.map((w) => h('div', { class: 'ca-data muted', 'data-testid': 'window-value' }, `${w.label}: ${w.text}`)),
      zero ? h('div', { class: 'muted', 'data-testid': 'zero-note' }, zero) : null,
      same.length ? h('div', { class: 'muted', 'data-testid': 'same-as' }, `${same.join(', ')}: the same at this precision.`) : null,
      ...differs.map((t) => h('div', { class: 'ca-data muted', 'data-testid': 'also-value' }, t)),
      explain,
      refs.length ? h('div', { class: 'ca-label', style: 'margin-top:4px' }, refs.join(' \u00b7 ')) : null),
    itemTag(m.status));
};
// The measure list in the catalogue's groups, a small heading per group
export const measureList = (measures, winFor = () => null) => groupedRows(measures).flatMap(({ group, rows }) => [
  group ? h('h3', { class: 'ca-label', style: 'margin:16px 0 4px', 'data-group': group.id }, group.title) : null,
  ...rows.map((r) => measureRow(r.m, r.also, winFor(r.m)))].filter(Boolean));

export const checksRows = (checks) => checks.map((c) => h('div', { class: 'mrow', 'data-check': c.id, 'data-result': c.result },
    h('div', null, h('div', null, c.label), h('div', { class: 'ca-data muted' }, isMissing(c.detail) ? NA : c.detail)),
    (() => { const [t, cls] = CHECK_TAG[c.result] || CHECK_TAG.unknown; return pill(t, cls); })()));
export const checksPanel = (checks) => panel('Input checks', null, ...checksRows(checks));

export async function render(el, detail, alive, reload) {
  const { clip, checks, measures } = detail;
  let hl = headlineOf(detail);          // ui-tidy-1228 (D-098): ONE set of headline numbers; refreshed after a correction
  const id = clip.id;
  el.replaceChildren(pageHead(clip.original_filename, 'Clip review'));
  const notices = h('div', { class: 'ca-stack', style: 'margin-bottom:24px' });
  const pageNote = statusNote({ testid: 'page-status-note', margin: '0 0 16px' });    // D-099: the page's one default-status note
  el.append(notices, pageNote);

  // tips follow-up (OD-38 to OD-41): no written observations, no pause list and no body-points panel on this page; the
  // reliability call is kept for the body-point warnings at the top
  let framesData = null, routes = [], holdData = null, cw = null, rel = null, tips = null, settings = {}, corr = null, mv = null;
  const done = clip.state === 'done';
  try { settings = await api.getSettings().catch(() => ({})); } catch (e) { settings = {}; }
  // job 7 (D-087, D-097): everything hold-based (hold layers, route check, Moves tab, route and move corrections) only
  // when the Settings switch "Show hold-based results (for testing)" is on; off by default
  const holdOn = settings.show_hold_results === true;
  try { [framesData, routes, , holdData, cw, rel, tips, corr, mv] = await Promise.all([api.getFrames(id), api.listRoutes().catch(() => []), loadCatalogue(), holdOn && api.hasHoldData(clip) ? api.holdData(id).catch(() => null) : null,
    done ? api.climbWindow(id).catch(() => null) : null, done ? api.reliability(id).catch(() => null) : null, done ? api.tips(id).catch(() => null) : null,
    done ? api.corrections(id).catch(() => null) : null, done && holdOn ? api.moves(id).catch(() => null) : null]); }
  catch (e) { notices.append(errorBanner(e, () => reload && reload())); }
  if (!alive()) return;
  const routeName = (rid) => (routes.find((r) => r.id === rid) || {}).name;
  const F = framesData ? prepare(framesData) : null;
  const cleanups = [];

  // head
  const route = clip.attempt.route_id ? routeName(clip.attempt.route_id) : null;
  el.firstChild.replaceWith(pageHead(`${clip.original_filename} \u00b7 ${route || 'No route'}`, 'Clip review',
    data(`${fmtSeconds(clip.video.duration_s)} \u00b7 ${clip.video.n_frames ?? NA} frames \u00b7 ${fmtNum(clip.video.fps, 2)} fps`, 'muted')));

  // input-check banners (never block); then the body points not seen for a long time in a row (tips follow-up, OD-39).
  // Filming and data-quality problems are shown here only, never in Things to try (OD-38).
  for (const c of checks.filter((x) => x.result === 'warn')) notices.append(banner('warn', c.label, c.detail));
  for (const w of (rel && rel.body_warnings) || []) { const b = banner('warn', w.label, w.detail); b.dataset.bodyWarning = w.group; notices.append(b); }

  const layers = { skeleton: true, com: true, holds: false, route: false, contacts: false };
  const left = h('div', { class: 'rv-left' });
  const aside = h('aside', { class: 'rv-aside' });
  const tipsSlot = h('div', { 'data-testid': 'tips-slot' });       // tips job, phase 5: "Things to try", above the charts
  const corrSlot = h('div', { 'data-testid': 'corrections-slot' });  // job 7, ui-tidy-1228: the one Corrections section
  el.append(corrSlot, tipsSlot, h('div', { class: 'rv-cols' }, left, aside));
  // D-098 item 7: the charts show the whole clip; the corrected start and end are shaded, never cut
  const shadeOf = () => (hl.corrected_by_you && hl.window ? { a: hl.window.start_s ?? 0, b: hl.window.end_s ?? (clip.video.duration_s || 1e9) } : null);
  const shadeNote = h('p', { class: 'muted', style: 'margin-top:8px;font-size:13px', 'data-testid': 'shade-note' });
  const drawShade = () => { const w = shadeOf(); speedChart && speedChart.setShade(w); timeline && timeline.setShade(w);
    shadeNote.textContent = w ? `The shaded part is your corrected start and end (${hl.window.text}). The chart shows the whole clip.` : ''; shadeNote.hidden = !w; };

  let player = null, speedChart = null, timeline = null, extraCharts = [];
  if (F && F.n) {
    player = createPlayer({ clip, F, layers, holdData, onTime: (t) => { speedChart && speedChart.setCursor(t); timeline && timeline.setCursor(t); } });
    cleanups.push(() => player.destroy());
    const seek = (t) => player.seek(t);
    player.failed.then(() => notices.append(banner('error', 'Video', 'The video could not be played. The charts and measures below still work. Reload the page; if the video still does not play, delete the clip and upload the video again.')));
    left.append(h('div', null, player.stage, player.controls),
      legend([['Left', 'border-color:var(--viz-left)'], ['Right', 'border-color:var(--viz-right)'], ['Filled across a gap (dotted)', 'border-color:var(--ink);border-top-style:dotted'], ['Centre of mass', 'border-color:var(--ink)']]));

    // pelvis speed
    const speed = F.series('pelvis_speed_torso_per_s');
    // tips follow-up, item 4 (OD-41): no pause bands while the pause measure is being checked
    const marks = cw && cw.status === 'ok' ? [{ key: 'start', t: cw.start.t_s, text: 'Start', dash: '1 0' },
      ...['A', 'B', 'C'].filter((k) => cw.ends[k]).map((k) => ({ key: k, t: cw.ends[k].t_s, text: k, dash: { A: '6 3', B: '2 2', C: '8 2 2 2' }[k] }))] : [];
    speedChart = lineChart({ series: [{ t: F.t, v: speed, cls: 'v-s1', name: 'this clip' }], tMax: F.duration, yUnit: 'torso lengths/s', bands: [], onSeek: seek, label: 'Hip speed over time', markers: marks,
      legendEl: legend([['This clip', 'border-color:var(--viz-trace-1)']]) });
    left.append(panel('Hip speed', itemTag(seriesStatus('pelvis_speed', measures)), speedChart.el, shadeNote));

    // four-state timeline
    const runs = F.runs('state').map((r) => ({ ...r, reason: r.v === 'unknown' ? F.text('state_unknown_reason', r.a) : '' }));
    const calmer = stateMeaning('immobility');
    timeline = stateTimeline({ runs, n: F.n, fps: F.fps, onSeek: seek, calmerLine: calmer });
    left.append(panel('Timeline', data(`0 s \u2014 ${fmtNum(F.duration, 1)} s`, 'faint'), timeline.el,
      calmer ? h('p', { class: 'muted', style: 'margin-top:8px;font-size:13px', 'data-testid': 'calmer-line' }, calmer) : null));
  } else if (framesData) left.append(empty('No frames', 'The clip has no frame data'));

  // right panel: export buttons always on top, then four tabs (one visible at a time); a long tab scrolls inside the panel
  const redraw = () => player && player.refresh();
  const layer = (name, key, avail = true) => h('div', { class: 'ca-layer', 'data-layer-row': key }, h('span', null, name),
    avail ? toggle(name, layers[key], (on) => { layers[key] = on; redraw(); }) : h('span', { class: 'ca-row', style: 'gap:12px' }, statusTag('not_available') || h('span', { class: 'ca-data faint' }, NA), toggle(name, false, () => {}, { disabled: true })));
  // hold layers (contract 0.2.0): on only when the clip has hold data; exploratory whenever shown
  const holdLayer = (name, key) => holdData ? h('div', { class: 'ca-layer', 'data-layer-row': key }, h('span', null, name), toggle(name, layers[key], (on) => { layers[key] = on; redraw(); })) : layer(name, key, false);
  // job 3, phase 2: the draft climb window as marked lines on the hip-speed chart (off by default)
  const cwText = !cw ? null : cw.status !== 'ok' ? cw.message
    : `Start ${fmtNum(cw.start.t_s, 1)} s. ${['A', 'B', 'C'].map((k) => `End ${k} (${cw.end_text[k].toLowerCase()}): ${cw.ends[k] ? fmtNum(cw.ends[k].t_s, 1) + ' s' : 'not found'}`).join('. ')}.`;
  const cwLayer = !cw ? null : h('div', { 'data-layer-row': 'climb_window' }, h('div', { class: 'ca-layer' }, h('span', null, 'Climb window (draft) ', h('span', { class: 'ca-tag ca-tag--warn' }, 'Draft')),
      toggle('Climb window (draft)', false, (on) => speedChart && speedChart.showMarkers(on), { disabled: cw.status !== 'ok' })),
    h('p', { class: 'muted', style: 'font-size:13px;margin:4px 0 8px', 'data-testid': 'cw-layer-text' }, cwText, cw.status === 'ok' ? ' Shown as lines on the hip speed chart, marked Start, A, B and C.' : null, cw.note ? ` ${cw.note}` : null));
  const layersTab = h('div', null, h('div', { class: 'ca-panel__head' }, label('Layers')), layer('Skeleton', 'skeleton'), layer('Centre of mass', 'com'), cwLayer,
    ...(holdOn ? [h('p', { class: 'muted', style: 'font-size:13px;margin:12px 0 4px', 'data-testid': 'hold-status-line' }, HOLD_STATUS_LINE), holdLayer('Holds', 'holds'), holdLayer('Route', 'route'), holdLayer('Contacts', 'contacts'),
      h('div', { style: 'margin-top:16px' }, btn(holdData ? 'Check the route' : 'Route check (not available)', { kind: 'ghost', sm: true, href: `#/clips/${id}/route`, testid: 'route-check' }))] : []));

  const section = (title, right, ...body) => h('div', { class: 'rv-sec' }, h('div', { class: 'ca-panel__head' }, label(title), right || null), ...body);

  // measures
  let measuresTab, linesSec = null, redrawMeasures = () => {};
  if (!hl.measures) measuresTab = h('div', null, empty('Not available', 'No measures were written for this clip'));
  else {
    const listBox = h('div', { 'data-testid': 'measure-list' });
    const cwNote = h('p', { class: 'muted', style: 'font-size:13px;margin:4px 0 0', 'aria-live': 'polite', 'data-testid': 'cw-note' });
    // D-098 item 4: the basis is marked once per block: an asterisk on the heading, one line, one Corrected by you label
    const headSlot = h('div', { class: 'ca-panel__head' });
    const basisNote = h('p', { style: 'font-size:13px;margin:4px 0 8px', 'data-testid': 'basis-note', 'aria-live': 'polite' });
    const linesHead = h('div', { class: 'ca-panel__head' });
    const linesBasis = h('p', { style: 'font-size:13px;margin:0 0 8px', 'data-testid': 'lines-basis-note' });
    const linesBox = h('div', { style: 'display:flex;flex-direction:column', 'data-testid': 'lines' });
    redrawMeasures = () => drawList();
    let rule = null;
    const inWindow = (m, w) => { const val = w && !isMissing(w.value) ? mValue({ ...m, basis: 'whole_clip', value: w.value }) : null; return val === null ? NA : val.replace(/share of (the whole clip|the clip)/, 'share of the window'); };
    const winFor = (m) => {
      const out = [];
      if (rule && cw && cw.windowed[rule] && cw.windowed[rule].available)
        out.push({ label: `Climb window, draft end ${rule}`, text: inWindow(m, cw.windowed[rule].measures.find((x) => x.id === m.id)) });   // a share of the whole clip becomes a share of the window
      return out;
    };
    const star = () => (hl.corrected_by_you ? ' *' : '');
    const drawList = () => {
      const ms = hl.measures || [];
      listBox.replaceChildren(...measureList(ms, winFor));
      headSlot.replaceChildren(label(`Measures${star()}`), h('span', { class: 'ca-row', style: 'gap:8px;align-items:center' }, hl.corrected_by_you ? corrPill() : null, data(String(ms.length), 'faint')));
      basisNote.textContent = hl.corrected_by_you ? hl.note : hl.unavailable_reason || '';
      basisNote.hidden = !basisNote.textContent;
      const main = hl.corrected_by_you ? 'The values for your corrected start and end stay the main result.' : 'The whole-clip values stay the main result.';
      const wv = rule && cw && cw.windowed[rule];
      cwNote.textContent = !rule ? `None: every value is for ${hl.corrected_by_you ? 'your corrected start and end' : 'the whole clip'}.`
        : cw.status !== 'ok' ? cw.message
        : !wv || !wv.available ? `${wv ? wv.reason : 'Not available.'} ${main}`
        : `Draft window: ${fmtNum(cw.start.t_s, 1)} s to ${fmtNum(cw.ends[rule].t_s, 1)} s (${fmtNum(wv.seconds, 1)} s; end ${rule}: ${cw.end_text[rule].toLowerCase()}). ${main}`;
      // the About tab's lines use the same headline numbers and the same single basis mark
      const lines = groupedRows(ms).flatMap((g) => g.rows).filter((r) => !isMissing(r.m.value));
      linesHead.replaceChildren(label(`What the clip shows${star()}`));
      linesBasis.textContent = hl.corrected_by_you ? hl.note : ''; linesBasis.hidden = !hl.corrected_by_you;
      linesBox.replaceChildren(...(lines.length ? lines.map(({ m }) => h('div', { class: 'mrow' }, h('span', null, mLabel(m), ' ', h('span', { class: 'ca-data' }, mValue(m)), zeroNote(m) ? h('span', { class: 'muted' }, ' ', zeroNote(m)) : null), itemTag(m.status))) : [h('p', { class: 'muted' }, NA)]));
    };
    const ruleSlot = h('div');
    const drawRule = () => ruleSlot.replaceChildren(seg([[null, 'None'], ['A', 'End A'], ['B', 'End B'], ['C', 'End C']], rule, (v) => { rule = v; drawRule(); drawList(); }, { label: 'Draft end rule' }));
    drawRule(); drawList();
    const ruleBox = cw ? h('div', { class: 'rv-sec', 'data-testid': 'cw-control', style: 'margin-bottom:8px' },
      h('div', { class: 'ca-row', style: 'gap:8px;align-items:center;flex-wrap:wrap' }, label('Draft end rule'), h('span', { class: 'ca-tag ca-tag--warn' }, 'Draft'), ruleSlot), cwNote) : null;
    measuresTab = h('div', null, headSlot, basisNote, statusNote({ testid: 'measures-status-note' }), ruleBox, listBox);
    linesSec = h('div', { class: 'rv-sec' }, linesHead, linesBasis, statusNote({ testid: 'lines-status-note' }), linesBox,
      h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'These lines are the measures.'));
  }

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
  // Tips follow-up: the Body points seen panel (OD-39) and the written observations (OD-41) are gone from this page. The
  // counts stay in GET /reliability and the CSV export.
  const goTo = (t, text, testid) => btn(text || `Go to ${fmtNum(t, 1)} s`, { kind: 'ghost', sm: true, testid, onClick: () => { if (player) { player.seek(t); player.stage.scrollIntoView({ block: 'nearest' }); } } });
  const checksSec = section('Input checks', null, ...checksRows(checks));
  checksSec.id = 'rv-input-checks'; checksSec.tabIndex = -1;
  const aboutTab = h('div', { class: 'ca-stack', style: 'gap:24px' },
    linesSec,
    checksSec,
    section('This attempt', saved, h('div', { class: 'ca-stack' },
      h('div', { class: 'ca-field' }, label('Outcome'), outcomeSlot), h('div', { class: 'ca-field' }, label('Route'), routeSel), h('div', { class: 'ca-field' }, label('Note'), note))),
    h('div', { class: 'ca-row' },
      clip.attempt.route_id ? btn('See this route', { kind: 'ghost', href: `#/routes/${clip.attempt.route_id}`, testid: 'see-route' }) : null,
      btn('Delete clip', { kind: 'danger', testid: 'delete-clip', onClick: async () => {
        if (!(await confirmDialog({ kicker: 'Delete clip', title: 'Delete this clip?', text: 'The video and its results are removed from this machine. This cannot be undone.' }))) return;
        try { await api.deleteClip(id); location.hash = '#/clips'; } catch (e) { notices.append(errorBanner(e)); } } })));

  // export: each button sits in the Export tab next to the sentence that says what the file is
  const exportMsg = h('div', { 'aria-live': 'polite' });
  const corrExportSlot = h('div', { 'data-testid': 'corr-export-slot' });
  const exportBtn = (text, kind) => {
    let busy = false;
    const b = btn(text, { kind: 'ghost', sm: true, testid: `export-${kind}`, onClick: async () => {
      if (busy) return;              // phase 6: the overlay takes seconds (12.8 s for an 80 s clip on an M2); say so, do not start twice
      busy = true; b.setAttribute('aria-busy', 'true'); b.setAttribute('aria-disabled', 'true');
      exportMsg.replaceChildren(banner('info', kind === 'overlay' ? 'Making the video' : 'Making the PDF',
        kind === 'overlay' ? 'The video with the skeleton is being made. This can take up to a minute for a long clip. It downloads when it is ready.' : 'The report is being made. It downloads when it is ready.'));
      let r;
      try { r = await api.probeExport(id, kind); } finally { busy = false; b.removeAttribute('aria-busy'); b.removeAttribute('aria-disabled'); }
      exportMsg.replaceChildren();
      if (r.unavailable) { b.disabled = true; b.append(' ', statusTag('not_available') || h('span', { class: 'ca-data faint' }, NA)); exportMsg.replaceChildren(); return; }
      if (!r.ok) { exportMsg.replaceChildren(banner('error', 'Export failed', r.message || (r.status ? `The server answered ${r.status}. Try again; if it fails again, restart the app.` : 'The server could not be reached. Check that the app is still running, then try again.'))); return; }
      const url = URL.createObjectURL(r.blob); const stem = (clip.original_filename || id).replace(/\.[^.]+$/, ''); const a = h('a', { href: url, download: `${stem}_${kind === 'overlay' ? 'overlay.mp4' : 'report.pdf'}` }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000);
    } });
    return b;
  };
  const fileRow = (key, name, text, button) => h('div', { class: 'mrow', 'data-export-row': key },
    h('div', null, h('div', null, name), h('div', { class: 'ca-data muted', id: `export-desc-${key}` }, text)), button);
  const described = (b, key) => { b.setAttribute('aria-describedby', `export-desc-${key}`); return b; };
  const exportTab = h('div', null, h('div', { class: 'ca-panel__head' }, label('Export')),
    fileRow('csv', 'CSV', 'One row per frame for the whole clip, as the server wrote it. It has no headline numbers, and your corrections do not change it.',
      described(btn('Download CSV', { kind: 'ghost', sm: true, href: api.url(`/clips/${id}/export/csv`), download: `${id}_frames.csv`, testid: 'export-csv' }), 'csv')),
    corrExportSlot,
    fileRow('overlay', 'Overlay video', 'The clip with the skeleton drawn on it, made when you ask.', described(exportBtn('Download video', 'overlay'), 'overlay')),
    fileRow('pdf', 'PDF report', 'A printable report: a front page with warnings and headline numbers, two charts with their data tables, all measures, what each measure means, and the method and limits. No video frames. Its front page says which basis the numbers use: the whole clip, or your corrected start and end.', described(exportBtn('Download PDF', 'pdf'), 'pdf')),
    exportMsg);

  // job 7: the Moves tab, only with the hold-based switch on (exploratory, unvalidated, never in the PDF)
  const holdsList = holdData ? holdData.holds.holds : [];
  const refreshCorr = async () => {
    let d2 = null;
    [corr, mv, d2] = await Promise.all([api.corrections(id).catch(() => corr), holdOn ? api.moves(id).catch(() => mv) : null, api.getClip(id).catch(() => null)]);
    if (!alive()) return;
    if (d2) hl = headlineOf(d2);         // D-098: a saved or undone start and end changes the headline basis
    drawCorrected();
  };
  const mt = holdOn && mv ? movesTab({ id, getMv: () => mv, player, holds: holdsList, onSaved: refreshCorr }) : null;
  const tabs = [['measures', 'Measures', measuresTab], ...(mt ? [['moves', 'Moves', mt.el]] : []), ['layers', 'Layers', layersTab], ['about', 'About this clip', aboutTab], ['export', 'Export', exportTab]];
  const tablist = h('div', { class: 'rv-tabs', role: 'tablist', 'aria-label': 'Clip details' });
  const panes = h('div', { class: 'rv-body', 'data-testid': 'rv-body' });
  const tabBtns = [], tabPanes = [];
  const select = (i, focus) => tabs.forEach(([k], j) => {
    tabBtns[j].setAttribute('aria-selected', String(i === j)); tabBtns[j].tabIndex = i === j ? 0 : -1; tabPanes[j].hidden = i !== j;
    if (i === j && focus) tabBtns[j].focus();
  });
  tabs.forEach(([k, text, content], i) => {
    const tb = h('button', { type: 'button', role: 'tab', id: `rv-tab-${k}`, 'aria-controls': `rv-pane-${k}`, 'data-tab': k,
      onclick: () => select(i),
      onkeydown: (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); select((i + d + tabs.length) % tabs.length, true); } else if (e.key === 'Home') { e.preventDefault(); select(0, true); } else if (e.key === 'End') { e.preventDefault(); select(tabs.length - 1, true); } } }, text);
    const pane = h('div', { role: 'tabpanel', id: `rv-pane-${k}`, 'aria-labelledby': `rv-tab-${k}`, 'data-pane': k }, content);
    tabBtns.push(tb); tabPanes.push(pane); tablist.append(tb); panes.append(pane);
  });
  select(0);
  aside.append(h('div', { class: 'ca-panel rv-panel', 'data-testid': 'rv-panel' }, tablist, panes));

  // job 7, ui-tidy-1228: one Corrections section (collapsed by default) on every done clip (D-090, D-097, D-099)
  const cp = done ? correctionsPanel({ id, clip, getCorr: () => corr, getMv: () => mv, player, onSaved: refreshCorr, holdOn,
    openMoves: () => { const i = tabs.findIndex(([k]) => k === 'moves'); if (i >= 0) { select(i, true); } } }) : null;
  if (cp) corrSlot.append(cp.el);
  function drawCorrected() {
    corrExportSlot.replaceChildren(
      ...(corr && corr.corrected ? [fileRow('corrections', 'Your corrections', 'What you corrected and the numbers worked out again from it, each marked corrected by you, and which basis the headline numbers use. Kept apart from the app’s output.',
        described(btn('Download corrections', { kind: 'ghost', sm: true, href: api.url(`/clips/${id}/export/corrections`), download: `${id}_corrections.json`, testid: 'export-corrections' }), 'corrections'))] : []),
      ...(holdOn && mv && mv.status === 'ok' ? [fileRow('moves', 'Moves (CSV)', 'The Moves tab as a table. Exploratory and unvalidated; rows you changed say corrected by you.',
        described(btn('Download moves', { kind: 'ghost', sm: true, href: api.url(`/clips/${id}/export/moves-csv`), download: `${id}_moves.csv`, testid: 'export-moves' }), 'moves'))] : []));
    redrawMeasures();
    drawShade();
    if (mt) mt.draw();
    if (cp) cp.draw();
  }
  drawCorrected();

  // tips job, phase 5 (OD-30): Things to try. At most 3 cards; the rest that fired in a small drop-down. Each card carries its
  // rule id, decision ids and time range as data attributes. Hidden by the Settings switch. No filming card (OD-38).
  if (tips && tips.show) {
    const L = tips.labels;
    const card = (c) => h('article', { class: 'ca-tip', 'data-rule': c.rule_id, 'data-card': c.card_id, 'data-evidence': c.evidence.id, 'data-about': c.about,
      'data-decisions': c.decision_refs.join(' '), 'data-time': c.time_range_s.join('-'), 'aria-label': c.title,
      style: 'border:1px solid var(--line);border-radius:8px;padding:12px 14px;display:flex;flex-direction:column;gap:6px;min-width:0' },
      h('div', { class: 'ca-row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, h('h3', { style: 'margin:0;font-size:15px' }, c.title)),
      h('div', null, label(L.saw), h('p', { style: 'margin:2px 0 4px', 'data-field': 'saw' }, c.saw.join(' ')),
        player ? goTo(c.jump_to_s, c.go_to_label, `tip-seek-${c.card_id}`) : null),
      h('div', null, label(L.try), h('p', { style: 'margin:2px 0 0', 'data-field': 'try' }, c.try)),
      h('div', { class: 'ca-row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, h('span', { class: 'ca-tag', 'data-field': 'evidence' }, `${L.evidence}: ${c.evidence.text}`)),
      h('p', { class: 'muted', style: 'margin:0;font-size:13px', 'data-field': 'limits' }, `${L.limits}: ${c.limits}`));
    const grid = (cs) => h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px' }, ...cs.map(card));
    tipsSlot.append(h('section', { class: 'ca-panel', style: 'margin-bottom:24px', 'data-testid': 'tips', 'aria-labelledby': 'tips-h' },
      h('div', { class: 'ca-panel__head' }, h('h2', { id: 'tips-h', class: 'ca-label', style: 'margin:0' }, tips.title)),
      h('p', { class: 'muted', style: 'font-size:13px;margin:0 0 12px' }, tips.note),
      tips.main.length ? h('div', { 'data-testid': 'tips-main' }, grid(tips.main)) : h('p', { 'data-testid': 'tips-empty', style: 'margin:0' }, tips.empty_text),
      tips.more.length ? h('details', { class: 'ca-details', style: 'margin-top:12px', 'data-testid': 'tips-more' },
        h('summary', { class: 'ca-label' }, `${tips.more_label} (${tips.more.length})`), h('div', { style: 'margin-top:8px' }, grid(tips.more))) : null));
  }

  return () => cleanups.forEach((f) => f());
}
