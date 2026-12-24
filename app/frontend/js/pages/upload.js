// Upload: drop zone, checks panel, filming guide (a dialog the first time, then always in the page).
import { h } from '../dom.js';
import { api } from '../api.js';
import { panel, label, btn, banner, errorBanner, infoDialog, progress } from '../ui.js';
import { pill } from '../tags.js';

const GUIDE = ['Camera fixed, square-on', 'Whole climb in frame', '5 s of empty wall first'];
// The four checks of CONTRACT section 6. They run after upload and never stop a clip.
const CHECKS = ['Climber found', 'Second person', 'Empty wall at start', 'Camera motion'];
const SEEN = 'ca.guideSeen';

const guideItems = (dark) => GUIDE.map((t, i) => h('div', { class: 'h2', style: 'padding:16px 0;border-bottom:1px solid var(--line)' }, t,
  h('sup', { class: 'ca-data', style: 'font-size:10px;color:var(--ink-faint);margin-left:4px' }, String(i + 1).padStart(2, '0'))));

export async function render(el, _p, alive) {
  let sex;
  try { sex = (await api.getSettings()).sex; } catch (e) { el.replaceChildren(errorBanner(e, () => render(el, _p, alive))); return; }
  if (!alive()) return;

  const notice = h('div', { 'aria-live': 'polite', style: 'margin-top:16px' });
  const input = h('input', { type: 'file', accept: 'video/mp4,video/quicktime,.mp4,.mov', class: 'sr', 'data-testid': 'file-input', tabindex: '-1', onchange: () => input.files[0] && send(input.files[0]) });
  const choose = btn('Choose a video', { testid: 'choose', disabled: !sex, onClick: () => input.click() });
  const zone = h('div', { class: 'ca-drop', 'data-testid': 'dropzone', 'aria-disabled': String(!sex), style: 'flex:2 1 520px;align-items:flex-start;text-align:left;padding:48px 32px',
    ondragover: (e) => { e.preventDefault(); if (sex) zone.classList.add('is-over'); }, ondragleave: () => zone.classList.remove('is-over'),
    ondrop: (e) => { e.preventDefault(); zone.classList.remove('is-over'); if (sex && e.dataTransfer.files[0]) send(e.dataTransfer.files[0]); } },
    h('div', { class: 'ca-drop__glyph' }), h('div', { class: 'h2', style: 'font-size:36px;line-height:40px' }, 'Drop a clip here'),
    h('span', { class: 'ca-label' }, 'MP4 \u00b7 MOV'), choose, input);

  const refusal = () => banner('warn', 'Set sex first', 'The centre of mass needs it. Uploading is refused until it is set.',
    h('div', { class: 'ca-row', style: 'margin-top:8px' }, btn('Open Settings', { sm: true, href: '#/settings', testid: 'to-settings' })));
  if (!sex) notice.append(refusal());

  let busy = false;
  async function send(file) {
    if (busy) return; busy = true; choose.disabled = true;
    notice.replaceChildren(h('div', { class: 'ca-stack' }, h('span', { class: 'ca-data' }, `Uploading ${file.name}`), progress(0.15)));
    try { const r = await api.uploadClip(file); location.hash = `#/clips/${r.id}`; }
    catch (e) {
      busy = false; choose.disabled = false;
      notice.replaceChildren(e.code === 'sex_required' ? refusal() : errorBanner(e));
    }
  }

  const checks = panel('Checks', pill('Run after upload', 'ca-tag--off'),
    ...CHECKS.map((c, i) => h('div', { style: `display:flex;justify-content:space-between;padding:14px 0;${i < CHECKS.length - 1 ? 'border-bottom:1px solid var(--line)' : ''}` }, h('span', null, c), h('span', { class: 'ca-data muted' }, '\u2014'))),
    h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'None of the checks stops a clip. Only an unreadable file does.'));

  el.replaceChildren(
    h('section', { style: 'padding:48px 0 48px' }, h('p', { class: 'ca-label', style: 'margin-bottom:24px' }, 'Fixed camera \u00b7 one climber'), h('h1', { class: 'xl', style: 'max-width:900px' }, 'Analyse a bouldering clip.')),
    h('div', { class: 'cols', style: 'align-items:stretch' }, zone, h('div', { style: 'flex:1 1 320px;min-width:0' }, checks)),
    notice,
    h('section', { class: 'inv', 'data-testid': 'filming', style: 'margin-top:64px;padding:0 32px' }, h('div', { class: 'cols', style: 'padding:64px 0;gap:48px' },
      h('div', { style: 'flex:1 1 260px' }, label('Filming')), h('div', { style: 'flex:2 1 520px;min-width:0' }, guideItems()))));

  let seen = false; try { seen = localStorage.getItem(SEEN) === '1'; } catch (e) { /* ignore */ }
  if (!seen) {
    await infoDialog({ kicker: 'Before you film', title: 'Filming guide', body: h('div', null, ...guideItems()) });
    try { localStorage.setItem(SEEN, '1'); } catch (e) { /* ignore */ }
  }
}
