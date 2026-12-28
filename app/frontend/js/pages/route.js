// Route page: attempts table with chosen measures, overlaid pelvis-speed chart, assign clips, compare two attempts.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, data, empty, btn, banner, errorBanner, seg, legend, confirmDialog, fieldError } from '../ui.js';
import { itemTag, statusNote, outcomeTag, pill, seriesStatus } from '../tags.js';
import { fmtDate, fmtValue, fmtNum, isMissing, NA } from '../format.js';
import { prepare } from '../frames.js';
import { lineChart } from '../charts.js';
import { createPlayer } from '../player.js';
import { measureList } from './review.js';
import { loadCatalogue, entry } from '../catalogue.js';
import { label as mLabel, value as mValue, isHidden, headlineOf } from '../measures.js';
import { gradeSelect, gradeOf, gradeText } from './routes.js';

// finish-1228-merge (DECISIONS.md D-102, contract 0.11.0): one 'Compare with care' warning banner, in the style of the
// different-bases warning (D-098). Each cause is one line; with no cause, the standing sentence alone.
function cautionBanner(caution, standing) {
  if (!caution) return h('div', { 'data-testid': 'compare-caution', 'data-causes': '' }, banner('warn', 'Compare with care', standing || null));
  return h('div', { 'data-testid': 'compare-caution', 'data-causes': caution.causes.join(' ') }, banner('warn', caution.title, null,
    h('ul', { style: 'margin:4px 0 0;padding-left:18px' }, ...caution.lines.map((x) => h('li', { 'data-line': x.id, style: 'margin:0 0 4px' }, x.text)))));
}

// the two sentences the Route page always shows beside a comparison; the same text as app/config/comparison_wording.json 'always'
// (a front-end test checks that they match), so they show even when the server is older or the compare call fails
export const ALWAYS = ['Repeating a route changes these numbers on its own, so a difference does not show that anything was done differently or better.',
  "The noise floor used for 'similar' covers pose noise only. It does not cover the practice effect, camera movement or differences between routes."];

const STYLES = [{ cls: 'v-s1', style: null, leg: 'border-color:var(--viz-trace-1)' }, { cls: 'v-s2', style: null, leg: 'border-color:var(--viz-trace-2);border-top-style:dashed' },
  { cls: 'v-s1', style: 'stroke:var(--viz-trace-3);stroke-dasharray:2 3', leg: 'border-color:var(--viz-trace-3);border-top-style:dotted' }];

export async function render(el, { id }, alive) {
  const root = h('div'); el.replaceChildren(root);
  const cleanups = []; const cache = { detail: {}, frames: {} };
  let mode = 'table', pickedMeasures = null, pickedChart = null, cmp = [null, null], editing = false;
  const clear = () => { cleanups.splice(0).forEach((f) => f()); };
  cleanups.push(() => {});

  const detail = async (cid) => (cache.detail[cid] ||= await api.getClip(cid));
  const framesOf = async (cid) => (cache.frames[cid] ||= prepare(await api.getFrames(cid)));

  async function load() {
    clear();
    let routes, clips;
    try { [routes, clips] = await Promise.all([api.listRoutes(), api.listClips(), loadCatalogue()]); } catch (e) { root.replaceChildren(pageHead('Route', 'Route'), errorBanner(e, load)); return; }
    if (!alive()) return;
    const route = routes.find((r) => r.id === id);
    if (!route) { root.replaceChildren(pageHead('Route', 'No such route'), empty('Not found', 'It may have been deleted', btn('Back to routes', { href: '#/routes' }))); return; }
    const mine = clips.filter((c) => c.route_id === id).sort((a, b) => a.created_at.localeCompare(b.created_at));
    const num = Object.fromEntries(mine.map((c, i) => [c.id, i + 1]));
    const done = mine.filter((c) => c.state === 'done').reverse();       // newest first
    const others = clips.filter((c) => c.route_id !== id);
    try { await Promise.all(done.map((c) => detail(c.id))); } catch (e) { root.replaceChildren(errorBanner(e, load)); return; }
    if (!alive()) return;

    const msg = h('div', { 'aria-live': 'polite' }), fail = (e) => msg.replaceChildren(errorBanner(e));
    // ui-tidy-1228 (D-098): every number here is the attempt's headline (the whole clip, or the corrected start and end)
    const hlOf = (cid) => headlineOf(cache.detail[cid]);
    const mlist = (done.length ? (hlOf(done[0].id).measures || []) : []).filter((m) => !(entry(m.id) || {}).shown_with && !isHidden(m.id));   // a measure shown with another is not a column of its own; a hidden one (OD-41) is not shown
    pickedMeasures ||= mlist.slice(0, 2).map((m) => m.id);
    pickedChart ||= done.slice(0, 3).map((c) => c.id);
    pickedChart = pickedChart.filter((x) => done.some((c) => c.id === x));
    cmp = cmp.map((x) => (done.some((c) => c.id === x) ? x : null)); if (!cmp[0]) cmp[0] = done[0]?.id || null; if (!cmp[1]) cmp[1] = done.find((c) => c.id !== cmp[0])?.id || null;

    // head
    const head = h('div', { class: 'head' },
      h('div', null, h('p', { class: 'ca-label', style: 'margin-bottom:12px', 'data-testid': 'eyebrow' }, `${mine.length} attempt${mine.length === 1 ? '' : 's'} \u00b7 ${gradeText(route.grade)}`), h('h1', { class: 'ttl' }, route.name)),
      h('div', { class: 'ca-row' },
        seg([['table', 'Table and chart'], ['compare', 'Compare two']], mode, (v) => { mode = v; load(); }, { label: 'Mode' }),
        btn('Edit', { kind: 'ghost', sm: true, testid: 'edit-route', onClick: () => { editing = !editing; load(); } })));
    const nodes = [head, statusNote({ testid: 'page-status-note', margin: '0 0 16px' }), msg];     // D-099: the page's one note

    if (editing) {
      const n = h('input', { class: 'ca-input', value: route.name, 'aria-label': 'Route name', 'data-testid': 'rename-input' }), g = gradeSelect(route.grade, 'rename-grade');
      nodes.push(h('div', { style: 'margin-bottom:24px' }, panel('Edit route', null, h('div', { class: 'ca-row stack-phone' }, h('div', { style: 'flex:1 1 240px' }, n), g,
        btn('Save', { testid: 'rename-save', onClick: async () => { try { await api.patchRoute(id, { name: n.value, grade: gradeOf(g) }); editing = false; load(); } catch (e) { fieldError(n, msg, e); } } }),
        btn('Cancel', { kind: 'ghost', onClick: () => { editing = false; load(); } }),
        btn('Delete route', { kind: 'danger', testid: 'delete-route', onClick: async () => {
          if (!(await confirmDialog({ kicker: 'Delete route', title: 'Delete this route?', text: 'The clips stay, but they become unassigned.' }))) return;
          try { await api.deleteRoute(id); location.hash = '#/routes'; } catch (e) { fail(e); } } })))));
    }

    // camera warning, from the API
    if (done.length >= 2) {
      try {
        const c = await api.compare(id, done.map((x) => x.id));
        // finish-1228-merge (D-102, contract 0.11.0): ONE 'Compare with care' warning per view. Table and chart: the page
        // `caution` (frame rate, picture size over every attempt), or the standing `warning` alone when nothing differs.
        // Compare two: the comparison's own caution takes this place (compareView), so the page warning is not shown twice.
        if (mode === 'table' && c) nodes.push(h('div', { style: 'margin-bottom:24px' }, cautionBanner(c.caution, c.warning)));
      } catch (e) { /* no warning shown if the call fails */ }
      // job 3, phase 6: always shown when attempts can be compared (the sentences are fixed; app/config/comparison_wording.json)
      nodes.push(h('div', { class: 'ca-stack', style: 'margin-bottom:24px', 'data-testid': 'cmp-always' }, ...ALWAYS.map((t) => h('p', { class: 'muted', style: 'margin:0' }, t))));
    }

    if (!mine.length) nodes.push(empty('No attempts yet', 'Assign clips to this route below'));
    else if (mode === 'table') nodes.push(await tableAndChart());
    else nodes.push(await compareView());

    // assign
    const sel = h('select', { class: 'ca-select', 'aria-label': 'Clip to assign', 'data-testid': 'assign-select', style: 'min-width:0;flex:1 1 240px' },
      ...others.map((c) => h('option', { value: c.id }, `${c.original_filename} \u00b7 ${fmtDate(c.created_at)}${c.route_id ? ' (on another route)' : ''}`)));
    nodes.push(h('div', { style: 'margin-top:48px' }, panel('Assign clips', null,
      others.length ? h('div', { class: 'ca-row stack-phone' }, sel, btn('Add to this route', { testid: 'assign', onClick: async () => { try { await api.patchClip(sel.value, { route_id: id }); load(); } catch (e) { fail(e); } } }))
        : h('p', { class: 'muted' }, 'Every clip is already on this route.'),
      h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'You assign clips by hand. Nothing is matched automatically'))));
    root.replaceChildren(...nodes);

    // ---- views ----
    async function tableAndChart() {
      const cols = mlist.filter((m) => pickedMeasures.includes(m.id));
      const picker = h('details', { style: 'margin-bottom:16px', 'data-testid': 'measure-picker' }, h('summary', { class: 'ca-label', style: 'cursor:pointer' }, 'Choose measures'),
        h('div', { class: 'ca-stack', style: 'margin-top:12px' }, mlist.map((m) => h('label', { class: 'ca-row', style: 'gap:8px' },
          h('input', { type: 'checkbox', checked: pickedMeasures.includes(m.id), 'data-measure-pick': m.id, onchange: (e) => { pickedMeasures = e.target.checked ? [...pickedMeasures, m.id] : pickedMeasures.filter((x) => x !== m.id); load(); } }), mLabel(m)))));
      const cell = (c, m) => { const mm = (hlOf(c.id).measures || []).find((x) => x.id === m.id); const v = mm ? mValue(mm) : null;
        return h('td', { class: 'ca-data', 'data-label': mLabel(m) }, v === null ? h('span', { class: 'faint' }, NA) : v); };
      const table = h('table', { class: 'ca-table stack', 'data-testid': 'attempts' },
        h('thead', null, h('tr', null, h('th', null, 'Attempt'), h('th', null, 'Outcome'), ...cols.map((m) => h('th', null, mLabel(m), itemTag(m.status) ? ' ' : null, itemTag(m.status))), h('th'))),
        h('tbody', null, mine.slice().reverse().map((c) => h('tr', { 'data-attempt': c.id },
          h('td', { class: 'ca-data', 'data-label': 'Attempt', 'data-basis': c.state === 'done' ? hlOf(c.id).basis : null }, `${num[c.id]} \u00b7 ${fmtDate(c.created_at)}${c.state === 'done' && hlOf(c.id).corrected_by_you ? ' *' : ''}`),
          h('td', { 'data-label': 'Outcome' }, outcomeTag(c.outcome) || h('span', { class: 'ca-data faint' }, NA)),
          ...cols.map((m) => (c.state === 'done' ? cell(c, m) : h('td', { class: 'ca-data faint', 'data-label': mLabel(m) }, NA))),
          h('td', { style: 'text-align:right' }, h('div', { class: 'ca-row', style: 'justify-content:flex-end;gap:8px' },
            btn('Open', { sm: true, kind: 'ghost', href: `#/clips/${c.id}` }),
            btn('Remove', { sm: true, kind: 'ghost', testid: 'unassign', onClick: async () => { try { await api.patchClip(c.id, { route_id: null }); load(); } catch (e) { fail(e); } } })))))));
      // chart
      const choose = h('div', { class: 'ca-row', style: 'margin-bottom:12px' }, done.map((c) => h('label', { class: 'ca-row', style: 'gap:6px' },
        h('input', { type: 'checkbox', checked: pickedChart.includes(c.id), disabled: !pickedChart.includes(c.id) && pickedChart.length >= 3, 'data-chart-pick': c.id,
          onchange: (e) => { pickedChart = e.target.checked ? [...pickedChart, c.id] : pickedChart.filter((x) => x !== c.id); load(); } }), `Attempt ${num[c.id]}`)));
      let chartBody;
      try {
        const fr = await Promise.all(pickedChart.map(framesOf));
        const series = pickedChart.map((cid, k) => ({ t: fr[k].t, v: fr[k].series('pelvis_speed_torso_per_s'), cls: STYLES[k].cls, style: STYLES[k].style, name: `attempt ${num[cid]}` }));
        const ch = lineChart({ series, tMax: Math.max(1, ...fr.map((f) => f.duration)), yUnit: 'torso lengths/s', label: 'Hip speed of the chosen attempts', legendEl: legend(pickedChart.map((cid, k) => [`Attempt ${num[cid]}`, STYLES[k].leg])) });
        chartBody = [ch.el, h('p', { class: 'ca-label', style: 'margin-top:8px' }, 'Each attempt runs on its own clock from its first frame. Attempts are not aligned.')];
      } catch (e) { chartBody = [errorBanner(e)]; }
      const status = seriesStatus('pelvis_speed', mlist);
      const starred = done.filter((c) => hlOf(c.id).corrected_by_you);
      const starNote = starred.length ? h('p', { style: 'font-size:13px;margin:8px 0 0', 'data-testid': 'basis-note' },
        `* Based on your corrected start and end (${starred.map((c) => `attempt ${num[c.id]}: ${hlOf(c.id).window.text}`).join('; ')}). The other attempts use the whole clip.`) : null;
      return h('div', { class: 'cols' },
        h('div', { style: 'flex:1 1 520px;min-width:0' }, panel('Attempts', null, done.length ? picker : null, h('div', { class: 'tbl-wrap' }, table), starNote)),
        h('div', { style: 'flex:1 1 520px;min-width:0' }, panel('Hip speed', itemTag(status), done.length ? choose : null, done.length ? chartBody : empty('Not available', 'No finished attempts yet'))));
    }

    async function compareView() {
      if (done.length < 2) return h('div', { 'data-testid': 'compare-empty' }, empty(done.length ? 'One attempt so far' : 'No finished attempts', 'Upload another to compare'));
      const pick = (k) => { const s = h('select', { class: 'ca-select', 'aria-label': `Attempt ${k ? 'B' : 'A'}`, 'data-testid': `cmp-${k}`, onchange: () => { cmp[k] = s.value; load(); } },
        done.map((c) => h('option', { value: c.id, selected: c.id === cmp[k] }, `Attempt ${num[c.id]} \u00b7 ${c.original_filename} \u00b7 ${fmtDate(c.created_at)}`))); return s; };
      // the measures of both attempts come from the compare endpoint (CONTRACT v0.1.1, section 8)
      const cmpData = await api.compare(id, [cmp[0], cmp[1]]);
      const side = async (cid, k) => {
        const d = cache.detail[cid], F = await framesOf(cid);
        const cd = cmpData.clips.find((x) => x.id === cid) || {};
        const cm = cd.measures || [];
        const box = h('div', { style: 'flex:1 1 280px;min-width:0', 'data-side': k }, h('div', { style: 'margin-bottom:8px' }, pick(k)));
        const layers = { skeleton: true, com: true };
        const pl = createPlayer({ clip: d.clip, F, layers }); cleanups.push(() => pl.destroy());
        const sideNote = cd.corrected_by_you ? h('p', { style: 'font-size:13px;margin:0 0 8px', 'data-testid': 'side-basis-note' }, cd.note) : null;
        box.append(h('div', { style: 'border:1px solid var(--line)' }, pl.stage), pl.controls, h('div', { style: 'margin-top:16px' }, panel(`Measures${cd.corrected_by_you ? ' *' : ''}`, null, sideNote, ...measureList(cm))));
        return { box, F };
      };
      const a = await side(cmp[0], 0), b = await side(cmp[1], 1);
      // job 3, phase 6 (OD-29): attempts named by clip name and date; whole-clip sentences from the server (wording in config/comparison_wording.json)
      const C = cmpData.comparison || null;
      const nameA = C ? C.a.name : `Attempt ${num[cmp[0]]}`, nameB = C ? C.b.name : `Attempt ${num[cmp[1]]}`;
      const ch = lineChart({ series: [{ t: a.F.t, v: a.F.series('pelvis_speed_torso_per_s'), cls: STYLES[0].cls, name: nameA }, { t: b.F.t, v: b.F.series('pelvis_speed_torso_per_s'), cls: STYLES[1].cls, name: nameB }], tMax: Math.max(a.F.duration, b.F.duration), yUnit: 'torso lengths/s', label: 'Hip speed of both attempts',
        legendEl: legend([[`A: ${nameA}`, STYLES[0].leg], [`B: ${nameB}`, STYLES[1].leg]]) });
      const sentences = !C ? null : panel('What differs between the two', null,
        h('p', { class: 'muted', style: 'font-size:13px;margin:0 0 8px', 'data-testid': 'cmp-intro' }, C.intro),
        h('ul', { style: 'margin:0;padding-left:18px', 'data-testid': 'cmp-sentences' }, ...C.sentences.map((x) => h('li', { style: 'margin:0 0 6px', 'data-measure': x.measure_id, 'data-verdict': x.verdict }, x.text))));
      // D-102: the one warning for these two attempts, above both players (the comparison's caution, else the standing sentence)
      const warn = h('div', { style: 'margin-bottom:24px' }, cautionBanner(C ? C.caution : null, cmpData.warning));
      return h('div', { 'data-testid': 'compare' }, warn, h('div', { class: 'cols', style: 'gap:16px' }, a.box, b.box),
        sentences ? h('div', { style: 'margin-top:24px' }, sentences) : null,
        h('div', { style: 'margin-top:24px' }, panel('Hip speed', itemTag(seriesStatus('pelvis_speed', mlist)), ch.el,
          h('p', { class: 'ca-label', style: 'margin-top:8px' }, 'Both attempts share one time axis, each from its own first frame. They are not aligned move by move.'))));
    }
  }
  await load();
  return clear;
}
