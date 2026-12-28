// Method and limits. Everything here is either fixed product text taken from the contract and the design, or comes
// from the measures the API returns. Where the contract has no text for a field the page says "Not available".
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, empty, btn, errorBanner } from '../ui.js';
import { statusTag, STATUS_ORDER, STATUS_NAMES } from '../tags.js';
import { NA, isMissing } from '../format.js';
import { versionRows } from './settings.js';
import { loadGuide, guideNodes, FALLBACK } from '../guide.js';

const SECTIONS = [['filming', 'Filming'], ['measures', 'Measures'], ['words', 'Words used'], ['tags', 'Reliability tags'], ['limits', 'What it cannot say'], ['version', 'Version']];

export async function render(el, _p, alive) {
  const index = h('ul', { class: 'ca-index', style: 'flex:1 1 240px;min-width:0' });
  const content = h('div', { style: 'flex:2 1 520px;min-width:0;display:flex;flex-direction:column;gap:24px' });
  el.replaceChildren(pageHead('How it works', 'Method and limits'), h('div', { class: 'cols', style: 'gap:48px' }, index, content));
  let current = 'filming';
  const secs = {};

  // Measures and tag meanings come from GET /catalogue (CONTRACT v0.1.1, section 5a). The catalogue is a draft.
  let cat = null, err = null, ver = null;
  let guide = null;
  try { [cat, ver, guide] = await Promise.all([api.catalogue(), api.version().catch(() => null), loadGuide()]); } catch (e) { err = e; }
  guide ||= FALLBACK;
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

  // job 9 (D-101): the whole filming guide, from docs/FILMING_GUIDE.md (GET /filming-guide); no session list since guide-and-log-tidy
  secs.filming = [panel(guide.title || 'Filming guide', null, h('div', { class: 'ca-stack', style: 'gap:24px', 'data-testid': 'filming-guide' }, ...guideNodes(guide)))];

  const draftNote = () => h('p', { class: 'ca-label', 'data-testid': 'draft-note' }, 'This text is a draft.');
  // second overnight run: measures in the catalogue's groups, one shared explanation per group (each sentence with its
  // DECISIONS.md refs), then each measure's own sentence. An older catalogue without groups shows one plain list.
  const byId = new Map(((cat && cat.measures) || []).map((m) => [m.id, m]));
  const measurePanel = (m, inGroup) => panel(m.label, statusOf[m.id] ? statusTag(statusOf[m.id]) : null, h('div', { 'data-catalogue-measure': m.id },
    inGroup ? h('p', { 'data-field': 'what_it_is' }, isMissing(m.what_it_is) ? NA : m.what_it_is) : three(m),
    h('p', { class: 'ca-label', style: 'margin-top:12px' }, [m.unit ? `Unit: ${m.unit}.` : '', (m.decision_refs || []).length ? `Decisions: ${m.decision_refs.join(', ')}.` : ''].filter(Boolean).join(' ') || NA), technical(m)));
  const groupBlock = (g) => h('section', { class: 'ca-stack', style: 'gap:16px', 'data-group': g.id, 'data-hidden': g.hidden ? 'true' : null },
    h('h2', { style: 'font-family:var(--font-display);font-size:22px;font-weight:400;margin:8px 0 0' }, g.title),
    g.hidden ? h('p', { 'data-testid': 'group-hidden-note' }, h('strong', null, 'Not shown for now. '), g.hidden_note) : null,   // tips follow-up (OD-41)
    h('div', { class: 'ca-stack', 'data-testid': 'group-explanation' }, g.explanation.map((e) => h('p', null, e.text, ' ', h('span', { class: 'ca-label' }, `(${e.refs.join(', ')})`)))),
    ...g.measures.map((id) => byId.get(id)).filter(Boolean).map((m) => measurePanel(m, true)));
  const groups = (cat && cat.groups) || [];
  const inGroups = new Set(groups.flatMap((g) => g.measures));
  secs.measures = err ? [errorBanner(err)] : !cat || !(cat.measures || []).length ? [empty('No measures listed', 'The catalogue is empty')]
    : [cat.draft ? draftNote() : null, ...groups.map(groupBlock), ...cat.measures.filter((m) => !inGroups.has(m.id)).map((m) => measurePanel(m, false))].filter(Boolean);

  // glossary (0.3.0): one word per idea; the four state names are a draft for the author to approve
  const gl = cat && cat.glossary;
  secs.words = !gl ? [empty('Not available', 'This server sends no glossary')] : [
    gl.draft ? draftNote() : null,
    panel('Words used', null, h('dl', { class: 'ca-stack', 'data-testid': 'glossary' }, gl.terms.map((t) => h('div', null, h('dt', { style: 'font-weight:500' }, t.word), h('dd', { class: 'muted', style: 'margin:0' }, t.means))))),
    panel('Timeline names', h('span', { class: 'ca-tag ca-tag--warn', 'data-testid': 'states-draft' }, 'Draft'), h('p', { class: 'muted', style: 'margin-bottom:12px' }, 'These names are a draft and may change.'),
      h('dl', { class: 'ca-stack', 'data-testid': 'glossary-states' }, gl.states.map((t) => h('div', null, h('dt', { style: 'font-weight:500' }, t.name), h('dd', { class: 'muted', style: 'margin:0' }, t.means))))),
  ].filter(Boolean);

  secs.version = [panel('Version', null, ...versionRows(ver))];

  const meaning = (s) => ((cat && cat.tags) || []).find((t) => t.id === s)?.meaning;
  secs.tags = [panel('Reliability tags', null, h('div', { class: 'ca-stack' }, STATUS_ORDER.map((s) => h('div', { class: 'mrow', 'data-tag-row': s },
    h('div', null, h('div', null, STATUS_NAMES[s]), h('div', { class: 'muted', 'data-testid': 'tag-meaning' }, meaning(s) || NA)), statusTag(s) || h('span'))),
    cat && cat.draft ? draftNote() : null,
    h('p', { class: 'ca-label' }, 'Every measure carries one tag. The tags are temporary.')))];

  secs.limits = [panel('What it cannot say', null, h('div', { class: 'ca-stack' },
    h('p', null, 'Holds, route and contacts are not available in this version. Their stage is skipped.'),
    h('p', null, 'Every speed and position measure assumes a fixed camera, square-on to the wall. When two attempts are compared, the app warns if the camera-motion check or the picture size differs between them; it does not measure the camera position.'),
    h('p', { 'data-testid': 'limits-tips' }, 'Things to try is a short list of ideas to test on your next go. Each card comes from a fixed rule. Each card says where its idea comes from. It may come from your own attempt, from how the body moves, or from a common tip. None of these ideas has been checked for this app. For now no rule is switched on, so every clip shows "Nothing stood out in this clip." The rules that use the holds stay off until a written check on labelled clips passes. The whole section is exploratory. The Settings switch hides it.'),
    h('p', { 'data-testid': 'limits-warnings' }, 'Problems with the filming or the body points are shown only as warnings. They sit at the top of the review and the PDF. A body point gets a warning when the app could not see it for a long time in a row. That cut comes from five clips and is not checked.'),
    h('p', { 'data-testid': 'limits-pauses' }, 'The pause measure is being checked. Until then the app shows no pauses, no pause count and no pause time. The spans in which the hips stayed still are kept in the CSV export as hips_still_spans.'),
    h('p', null, 'The climb window is a draft. Its start and its three possible ends come from the body points only, and every measure uses the whole clip unless you choose a draft end rule. Its cut-offs are kept in seconds and turned into frames with each clip\u2019s own frame rate.'),
    h('p', null, "When two attempts are compared, 'similar' means the difference is no larger than pose noise alone can make. That covers pose noise only, not the practice effect, camera movement or differences between routes."),
    h('p', null, 'Repeating a route changes the numbers on its own, so a difference between attempts does not show that anything was done differently.')))];

  const draw = () => {
    index.replaceChildren(...SECTIONS.map(([k, name], i) => h('li', { 'aria-current': k === current ? 'true' : null, style: 'cursor:pointer', 'data-section': k,   // the button is the inner span (axe: a <ul> holds only list items)
      onclick: () => { current = k; draw(); }, onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); current = k; draw(); } } },
      h('span', { role: 'button', tabindex: '0', 'aria-current': k === current ? 'true' : null }, name, h('sup', { 'aria-hidden': 'true' }, String(i + 1).padStart(2, '0'))))));
    content.replaceChildren(...secs[current]);
  };
  draw();
}
