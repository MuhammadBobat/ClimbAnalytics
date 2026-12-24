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

  // Measures and tag meanings come from GET /catalogue (CONTRACT v0.1.1, section 5a). The catalogue is a draft.
  let cat = null, err = null;
  try { cat = await api.catalogue(); } catch (e) { err = e; }
  // Each catalogue entry carries its own status tag (measure_catalogue.json "status", overnight phase 2).
  const statusOf = {};
  ((cat && cat.measures) || []).forEach((m) => { if (m.status) statusOf[m.id] = m.status; });
  if (!alive()) return;

  // Plain-language catalogue fields (CONTRACT 0.1.4): what it is, why you might care, what it cannot say.
  const col = (title, text, key) => h('div', { style: 'flex:1 1 200px', 'data-field': key }, h('h3', { class: 'ca-label', style: 'margin-bottom:8px' }, title), h('p', null, isMissing(text) ? NA : text));
  const three = (m) => h('div', { class: 'cols', style: 'gap:32px' },
    col('What it is', m.what_it_is, 'what_it_is'), col('Why you might care', m.why_you_might_care, 'why_you_might_care'), col('What it cannot say', m.cannot_say, 'cannot_say'));
  const technical = (m) => m.technical ? h('details', { class: 'ca-details', style: 'margin-top:12px' }, h('summary', { class: 'ca-label' }, 'Technical wording'),
    h('p', { class: 'muted', style: 'margin-top:8px' }, `${m.technical.label}. ${m.technical.shows} ${m.technical.cannot_say}`)) : null;

  secs.filming = [panel('Filming', null, h('ul', { class: 'ca-index' },
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'Camera fixed, square-on')),
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'Whole climb in frame')),
    h('li', { style: 'color:var(--ink)' }, h('span', null, '5 s of empty wall first')),
    h('li', { style: 'color:var(--ink)' }, h('span', null, 'One climber'))))];

  const draftNote = () => h('p', { class: 'ca-label', 'data-testid': 'draft-note' }, 'Draft text. The author will edit it.');
  secs.measures = err ? [errorBanner(err)] : !cat || !(cat.measures || []).length ? [empty('No measures listed', 'The catalogue is empty')]
    : [cat.draft ? draftNote() : null, ...cat.measures.map((m) => panel(m.label, statusOf[m.id] ? statusTag(statusOf[m.id]) : null, h('div', { 'data-catalogue-measure': m.id }, three(m),
      h('p', { class: 'ca-label', style: 'margin-top:12px' }, [m.unit ? `Unit: ${m.unit}.` : '', (m.decision_refs || []).length ? `Decisions: ${m.decision_refs.join(', ')}.` : ''].filter(Boolean).join(' ') || NA), technical(m))))].filter(Boolean);

  const meaning = (s) => ((cat && cat.tags) || []).find((t) => t.id === s)?.meaning;
  secs.tags = [panel('Reliability tags', null, h('div', { class: 'ca-stack' }, STATUS_ORDER.map((s) => h('div', { class: 'mrow', 'data-tag-row': s },
    h('div', null, h('div', null, STATUS_NAMES[s]), h('div', { class: 'muted', 'data-testid': 'tag-meaning' }, meaning(s) || NA)), statusTag(s) || h('span'))),
    cat && cat.draft ? draftNote() : null,
    h('p', { class: 'ca-label' }, 'Every measure carries one tag. The tags are temporary.')))];

  secs.limits = [panel('What it cannot say', null, h('div', { class: 'ca-stack' },
    h('p', null, 'Holds, route and contacts are not available in this version. Their stage is skipped.'),
    h('p', null, 'Every speed and position measure assumes a fixed camera, square-on to the wall. Camera position is not checked when clips are compared.'),
    h('p', null, 'Behaviour interpretation and written feedback are not built. The review shows measures only.')))];

  const draw = () => {
    index.replaceChildren(...SECTIONS.map(([k, name], i) => h('li', { 'aria-current': k === current ? 'true' : null, style: 'cursor:pointer', 'data-section': k,   // the button is the inner span (axe: a <ul> holds only list items)
      onclick: () => { current = k; draw(); }, onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); current = k; draw(); } } },
      h('span', { role: 'button', tabindex: '0', 'aria-current': k === current ? 'true' : null }, name, h('sup', { 'aria-hidden': 'true' }, String(i + 1).padStart(2, '0'))))));
    content.replaceChildren(...secs[current]);
  };
  draw();
}
