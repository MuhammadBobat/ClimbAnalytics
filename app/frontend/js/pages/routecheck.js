// Route check (CONTRACT 0.2.0, hold layer, EXPLORATORY): the reference frame with the hold polygons and the route the
// app found. Tap (or Enter / Space on) a hold to add it to the route or take it out, then save. Job 7 (0.8.0): the
// correction is marked Corrected by you and changes the top hold in the Moves tab; it never changes a whole-clip measure and
// is never a label (D-090, D-097). Shown only with the Settings switch for hold-based results on. When the hold layer was not
// run (its five settings are unset), the screen says so.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, banner, btn, empty, errorBanner } from '../ui.js';

const SVGNS = 'http://www.w3.org/2000/svg';
const mk = (tag, attrs) => { const e = document.createElementNS(SVGNS, tag); for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v); return e; };
const CLASS_NAME = { hold: 'Hold', volume: 'Volume', descent_hold: 'Descent hold' };
const EXPLORATORY = 'Exploratory. The holds and the route are found automatically and their accuracy has not been checked.';

export async function render(el, { id }, alive) {
  el.replaceChildren(pageHead('Route check', 'Check the route'));
  let detail, data, layer, settings;
  try { [detail, layer, settings] = await Promise.all([api.getClip(id), api.holdLayer().catch(() => null), api.getSettings().catch(() => ({}))]); data = settings.show_hold_results === true && api.hasHoldData(detail.clip) ? await api.holdData(id) : null; }
  catch (e) { el.append(errorBanner(e, () => render(el, { id }, alive))); return; }
  if (!alive()) return;
  const clip = detail.clip;
  el.firstChild.replaceWith(pageHead(`${clip.original_filename} \u00b7 Route check`, 'Check the route', btn('Back to the clip', { kind: 'ghost', href: `#/clips/${id}` })));
  if (settings.show_hold_results !== true) {
    el.append(empty('Switched off', 'Hold-based results are switched off.', h('div', { class: 'ca-stack', style: 'max-width:60ch;text-align:left' },
      h('p', { 'data-testid': 'hold-switch-off' }, 'They stay off for normal use until the hold check passes. To test them, turn on Show hold-based results (for testing) in Settings.'),
      btn('Back to the clip', { kind: 'ghost', href: `#/clips/${id}` }))));
    return;
  }
  if (!data) {
    const unset = (layer && layer.unset_params) || [];
    el.append(empty('Not available', 'Holds and route were not found for this clip.',
      h('div', { class: 'ca-stack', style: 'max-width:60ch;text-align:left' },
        h('p', null, 'The hold layer is switched off. It needs five settings that are not set yet, so the app does not look for holds or a route.'),
        unset.length ? h('ul', { 'data-testid': 'unset-params' }, unset.map((k) => h('li', { class: 'ca-data' }, k))) : null,
        btn('Back to the clip', { kind: 'ghost', href: `#/clips/${id}` }))));
    return;
  }

  const { holds, route } = data;
  const found = new Set(route.found_route_hold_ids || route.route_hold_ids || []);
  let inRoute = new Set(route.route_hold_ids || []);
  const start = new Set(route.start_holds || []);
  const W = clip.video.width, H = clip.video.height;
  const msg = h('div', { 'aria-live': 'polite', 'data-testid': 'route-msg' });

  const img = h('img', { src: api.url(`/clips/${id}/reference-frame`), alt: 'Reference frame of the wall used to find the holds', style: 'width:100%;height:100%;object-fit:contain;display:block' });
  const svg = mk('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'xMidYMid meet', style: 'position:absolute;inset:0;width:100%;height:100%', 'data-testid': 'hold-map', role: 'group', 'aria-label': 'Holds on the wall' });
  const shapes = new Map();
  const nameOf = (hd) => `${CLASS_NAME[hd.class] || hd.class} ${hd.id}`;
  const stateText = (hd) => hd.class !== 'hold' ? 'not a route hold' : (inRoute.has(hd.id) ? 'in the route' : 'not in the route') + (start.has(hd.id) ? ', start hold' : '');
  const redraw = () => {
    for (const hd of holds.holds) {
      const s = shapes.get(hd.id); if (!s) continue;
      const on = inRoute.has(hd.id);
      s.setAttribute('class', hd.class !== 'hold' ? 'v-hold' : start.has(hd.id) && on ? 'v-hold-start' : on ? 'v-hold-route' : 'v-hold');
      if (hd.class === 'hold') s.setAttribute('aria-pressed', String(on));     // a volume is an image, not a toggle
      s.setAttribute('aria-label', `${nameOf(hd)}, ${stateText(hd)}`);
      s.dataset.inRoute = String(on);
    }
    list.querySelectorAll('input[data-hold]').forEach((i) => { i.checked = inRoute.has(Number(i.dataset.hold)); });
    count.textContent = `${inRoute.size} hold${inRoute.size === 1 ? '' : 's'} in the route${route.corrected ? ' (corrected by you)' : changed() ? ' (not saved)' : ''}`;
  };
  const changed = () => inRoute.size !== new Set(route.route_hold_ids).size || [...inRoute].some((i) => !(route.route_hold_ids || []).includes(i));
  const flip = (hd) => { if (hd.class !== 'hold') return; if (inRoute.has(hd.id)) inRoute.delete(hd.id); else inRoute.add(hd.id); redraw(); };
  for (const hd of holds.holds) {
    const poly = mk('polygon', { points: hd.polygon.map((p) => p.join(',')).join(' '), 'data-hold': hd.id, tabindex: hd.class === 'hold' ? '0' : '-1', role: hd.class === 'hold' ? 'button' : 'img', 'data-kind': hd.class });
    poly.addEventListener('click', () => flip(hd));
    poly.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(hd); } });
    shapes.set(hd.id, poly); svg.append(poly);
  }
  const stage = h('div', { class: 'stage', style: `position:relative;aspect-ratio:${W}/${H};max-height:70vh;background:var(--surface-2)` }, img, svg);

  // list alternative (keyboard and screen-reader users, small screens): one checkbox per route-able hold
  const list = h('div', { class: 'ca-stack', 'data-testid': 'hold-list', style: 'gap:0' },
    holds.holds.filter((x) => x.class === 'hold').map((hd) => h('label', { class: 'mrow', style: 'cursor:pointer' },
      h('span', null, nameOf(hd), start.has(hd.id) ? h('span', { class: 'ca-label', style: 'margin-left:8px' }, 'start') : null, found.has(hd.id) ? null : h('span', { class: 'ca-label', style: 'margin-left:8px' }, 'not found by the app')),
      h('input', { type: 'checkbox', 'data-hold': hd.id, 'aria-label': `${nameOf(hd)} in the route`, onchange: () => flip(hd) }))));
  const count = h('span', { class: 'ca-data', 'data-testid': 'route-count' });

  const save = btn('Save correction', { testid: 'save-route', onClick: async () => {
    const add = [...inRoute].filter((i) => !found.has(i)), remove = [...found].filter((i) => !inRoute.has(i));
    try { const r = await api.putRouteCorrection(id, { add, remove }); route.route_hold_ids = r.route_hold_ids; route.corrected = r.corrected; inRoute = new Set(r.route_hold_ids); redraw(); msg.replaceChildren(banner('info', 'Saved', 'Your correction is saved and marked Corrected by you. It changes the top hold in the Moves tab. It does not change any whole-clip measure.')); }
    catch (e) { msg.replaceChildren(errorBanner(e)); } } });
  const reset = btn('Back to the found route', { kind: 'ghost', testid: 'reset-route', onClick: async () => {
    try { const r = await api.resetRouteCorrection(id); route.route_hold_ids = r.route_hold_ids; route.corrected = false; inRoute = new Set(r.route_hold_ids); redraw(); msg.replaceChildren(banner('info', 'Reset', 'The route is the one the app found.')); }
    catch (e) { msg.replaceChildren(errorBanner(e)); } } });

  // ui-tidy-1228 (D-099): the page's one status line (the Route panel no longer repeats it as a tag)
  el.append(h('div', { style: 'margin-bottom:16px' }, banner('warn', 'Exploratory and unvalidated', EXPLORATORY)),
    h('div', { class: 'cols', style: 'align-items:flex-start' },
      h('div', { style: 'flex:2 1 480px;min-width:0' }, stage,
        h('p', { class: 'ca-label', style: 'margin-top:8px' }, 'Tap a hold to add it to the route or take it out. Solid outline: in the route. Dashed: not in the route. Thick: start hold.')),
      h('div', { style: 'flex:1 1 300px;min-width:0;display:flex;flex-direction:column;gap:16px' },
        panel('Route', null, h('div', { class: 'mrow' }, h('span', null, 'Found by the app'), h('span', { class: 'ca-data', 'data-testid': 'route-status' }, route.status === 'ok' ? `${found.size} holds` : String(route.status || 'not available').replace(/_/g, ' '))), h('div', { class: 'mrow' }, count),
          h('div', { class: 'ca-row', style: 'margin-top:12px' }, save, reset), msg),
        panel('Holds', null, list))));
  redraw();
}
