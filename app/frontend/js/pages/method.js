// Method and limits. Everything here is either fixed product text taken from the contract and the design, or comes
// from the measures the API returns. Where the contract has no text for a field the page says "Not available".
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, empty, btn, errorBanner } from '../ui.js';
import { statusTag, STATUS_ORDER, STATUS_NAMES } from '../tags.js';
import { NA, isMissing } from '../format.js';

const SECTIONS = [['filming', 'Filming'], ['measures', 'Measures'], ['tags', 'Reliability tags'], ['limits', 'What it cannot say']];

export async function render(el, _p, alive) {
  const index = h('ul', { class: 'ca-index', style: 'flex:1 1 240px;min-width:0' });
  const content = h('div', { style: 'flex:2 1 520px;min-width:0;display:flex;flex-direction:column;gap:24px' });
  el.replaceChildren(pageHead('How it works', 'Method and limits'), h('div', { class: 'cols', style: 'gap:48px' }, index, content));
  let current = 'filming';
  const secs = {};

  // Measures come from the first finished clip: there is no separate catalogue endpoint in the contract.
  let measures = null, err = null;
  try {
    const clips = await api.listClips();
    const done = clips.find((c) => c.state === 'done');
    if (done) measures = (await api.getClip(done.id)).measures;
  } catch (e) { err = e; }
  if (!alive()) return;

  const two = (a, b) => h('div', { class: 'cols', style: 'gap:32px' },
    h('div', { style: 'flex:1 1 240px' }, h('p', { class: 'ca-label', style: 'margin-bottom:8px' }, 'What it shows'), h('p', null, a)),
    h('div', { style: 'flex:1 1 240px' }, h('p', { class: 'ca-label', style: 'margin-bottom:8px' }, 'What it cannot say'), h('p', null, b)));

  secs.filming = [panel('Filming', null, h('ul', { class: 'ca-index' },
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'Camera fixed, square-on')),
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'Whole climb in frame')),
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'Empty wall at the start')),
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'One climber'))))];

  secs.measures = err ? [errorBanner(err)] : !measures ? [empty('No measures listed yet', 'They are listed here after the first clip is processed')]
    : measures.map((m) => panel(m.label, statusTag(m.status), two(
      [m.unit ? `Unit: ${m.unit}. ` : '', m.source ? `Source: ${m.source}. ` : '', (m.decision_refs || []).length ? `Decisions: ${m.decision_refs.join(', ')}.` : ''].join('') || NA,
      isMissing(m.note) ? NA : m.note)));

  secs.tags = [panel('Reliability tags', null, h('div', { class: 'ca-stack' }, STATUS_ORDER.map((s) => h('div', { class: 'mrow', 'data-tag-row': s }, h('span', null, STATUS_NAMES[s]), statusTag(s) || h('span'))),
    h('p', { class: 'ca-label' }, 'Every measure carries one tag. The tags are temporary.')))];

  secs.limits = [panel('What it cannot say', null, h('div', { class: 'ca-stack' },
    h('p', null, 'Holds, route and contacts are not available in this version. Their stage is skipped.'),
    h('p', null, 'Every speed and position measure assumes a fixed camera, square-on to the wall. Camera position is not checked when clips are compared.'),
    h('p', null, 'Behaviour interpretation and written feedback are not built. The review shows measures only.')))];

  const draw = () => {
    index.replaceChildren(...SECTIONS.map(([k, name], i) => h('li', { 'aria-current': k === current ? 'true' : null, style: 'cursor:pointer', tabindex: '0', role: 'button', 'data-section': k,
      onclick: () => { current = k; draw(); }, onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); current = k; draw(); } } },
      h('span', null, name, h('sup', null, String(i + 1).padStart(2, '0'))))));
    content.replaceChildren(...secs[current]);
  };
  draw();
}
