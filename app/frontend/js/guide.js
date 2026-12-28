// Filming guide (job 9, DECISIONS.md D-101). The one source is docs/FILMING_GUIDE.md, served as written by
// GET /api/filming-guide; this file reads its few shapes (# title, paragraphs, ## sections, "- " lines, "- [ ] " ticks)
// and draws it. Shown once on first use (Upload page dialog) and on the Method page.
import { h } from './dom.js';
import { api } from './api.js';

// What the guide said before job 9, kept for an older server that has no guide endpoint.
export const FALLBACK = { title: 'Filming guide', intro: [], sections: [{ title: 'Filming', kind: 'list', text: [],
  items: ['Camera fixed, square-on', 'Whole climb in frame', '5 s of empty wall first', 'One climber'] }] };

export function parseGuide(md) {
  const g = { title: null, intro: [], sections: [] };
  let sec = null;
  for (const raw of String(md || '').split('\n')) {
    const line = raw.trim();
    if (!line) continue;
    if (line.startsWith('## ')) { sec = { title: line.slice(3).trim(), kind: 'list', text: [], items: [] }; g.sections.push(sec); continue; }
    if (line.startsWith('# ')) { g.title = line.slice(2).trim(); continue; }
    const tick = line.match(/^- \[[ xX]\] (.*)$/), item = line.match(/^- (.*)$/);
    if (sec && (tick || item)) { if (tick) sec.kind = 'checklist'; sec.items.push((tick || item)[1].trim()); continue; }
    (sec ? sec.text : g.intro).push(line);
  }
  return g;
}

let cached = null;
export async function loadGuide() {
  if (cached) return cached;
  try { const r = await api.filmingGuide(); cached = { ...parseGuide(r.markdown), source: r.source }; }
  catch (e) { return { ...FALLBACK, fallback: true }; }
  return cached;
}

// One section: its heading, any sentence under it, then its lines (a list, or a checklist with an empty box per line).
export function sectionNode(s, { headingTag = 'h3' } = {}) {
  const box = s.kind === 'checklist';
  return h('section', { class: 'ca-stack', style: 'gap:8px', 'data-guide-section': s.title },
    h(headingTag, { class: 'ca-label', style: 'margin:0' }, s.title),
    ...s.text.map((t) => h('p', { class: 'muted', style: 'margin:0' }, t)),
    h('ul', { style: `margin:0;padding-left:${box ? '0' : '18px'};${box ? 'list-style:none' : ''}`, 'data-guide-kind': s.kind },
      ...s.items.map((t) => h('li', { style: 'margin:0 0 4px' }, box ? h('span', { 'aria-hidden': 'true', style: 'margin-right:8px' }, '\u2610') : null, t))));
}

export function guideNodes(g, { only = null } = {}) {
  const secs = only ? g.sections.filter(only) : g.sections;
  return [...g.intro.map((t) => h('p', { style: 'margin:0' }, t)), ...secs.map((s) => sectionNode(s))];
}
