// Upload: drop zone, checks panel, filming guide (a dialog the first time, then always in the page).
import { h } from '../dom.js';
import { api } from '../api.js';
import { panel, label, btn, banner, errorBanner, infoDialog, progress } from '../ui.js';
import { pill } from '../tags.js';
import { fmtBytes, fmtSeconds, fmtNum } from '../format.js';
import { loadGuide, guideNodes } from '../guide.js';

const GUIDE = ['Camera fixed, square-on', 'Whole climb in frame', '5 s of empty wall first'];
// The four checks of CONTRACT section 6. They run after upload and never stop a clip.
const CHECKS = ['Climber found', 'Second person', 'Empty wall at start', 'Camera motion', 'Picture upright', 'Frame rate', 'Picture size', 'Clip length', 'Climber size'];   // 0.3.0: input warnings
const SEEN = 'ca.guideSeen';
const PROBLEM_TITLE = { file_too_large: 'File too large', clip_too_long: 'Clip too long', unreadable: 'Not a readable video', empty_file: 'Empty file', low_disk: 'Not enough disk space' };

const guideItems = (dark) => GUIDE.map((t, i) => h('div', { class: 'h2', style: 'padding:16px 0;border-bottom:1px solid var(--line)' }, t,
  h('sup', { class: 'ca-data', style: 'font-size:10px;color:var(--ink-faint);margin-left:4px' }, String(i + 1).padStart(2, '0'))));

export async function render(el, _p, alive) {
  let sex, lim = null;
  try { sex = (await api.getSettings()).sex; } catch (e) { el.replaceChildren(errorBanner(e, () => render(el, _p, alive))); return; }
  try { lim = await api.limits(); } catch (e) { /* no limits shown; the server still checks */ }
  if (!alive()) return;

  const notice = h('div', { 'aria-live': 'polite', id: 'upload-notice', 'data-testid': 'upload-notice', style: 'margin-top:16px' });
  const input = h('input', { type: 'file', accept: 'video/mp4,video/quicktime,.mp4,.mov', class: 'sr', 'aria-label': 'Choose a video file', 'data-testid': 'file-input', tabindex: '-1', onchange: () => { const f = input.files[0]; input.value = ''; if (f) pick(f); } });
  const choose = btn('Choose a video', { testid: 'choose', disabled: !sex, onClick: () => input.click() });
  choose.setAttribute('aria-describedby', 'upload-notice');
  const limitText = lim ? `Up to ${lim.max_file_text} and ${lim.max_duration_text}` : null;
  const zone = h('div', { class: 'ca-drop', 'data-testid': 'dropzone', 'aria-disabled': String(!sex), style: 'flex:2 1 520px;align-items:flex-start;text-align:left;padding:48px 32px',
    ondragover: (e) => { e.preventDefault(); if (sex) zone.classList.add('is-over'); }, ondragleave: () => zone.classList.remove('is-over'),
    ondrop: (e) => { e.preventDefault(); zone.classList.remove('is-over'); if (sex && e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]); } },
    h('div', { class: 'ca-drop__glyph' }), h('div', { class: 'h2', style: 'font-size:36px;line-height:40px' }, 'Drop a clip here'),
    h('span', { class: 'ca-label' }, 'MP4 \u00b7 MOV'), limitText ? h('span', { class: 'ca-label', 'data-testid': 'limits' }, limitText) : null, choose, input);

  const refusal = () => banner('warn', 'Set sex first', 'The app needs it to estimate your centre of mass. Uploading is refused until it is set.',
    h('div', { class: 'ca-row', style: 'margin-top:8px' }, btn('Open Settings', { sm: true, href: '#/settings', testid: 'to-settings' })));
  // overnight phase 8: with no sex set, the notice sits above the drop zone, where a first-time user looks first
  const sexNotice = sex ? null : h('div', { style: 'margin-bottom:16px', 'data-testid': 'sex-notice' }, refusal());

  let busy = false;
  const problem = (title, text) => { notice.replaceChildren(banner('error', title, text)); };
  // 1. size against the limit in the browser (the file is not sent); 2. the server reads the file's facts (nothing kept);
  // 3. a confirmation with the facts and the time estimate; 4. upload on Start.
  async function pick(file) {
    if (busy) return;
    if (lim && file.size > lim.max_file_bytes) { problem('File too large', `This file is ${fmtBytes(file.size)}. The largest file the app takes is ${lim.max_file_text}. Trim the clip, or save it at a lower quality, then choose it again.`); return; }
    if (file.size === 0) { problem('Empty file', 'This file is empty (0 bytes). Choose a video file.'); return; }
    busy = true; choose.disabled = true;
    notice.replaceChildren(h('div', { class: 'ca-stack' }, h('span', { class: 'ca-data' }, `Checking ${file.name}`), progress(0.1, 'Checking the file')));
    let pr;
    try { pr = await api.probeClip(file); }
    catch (e) { busy = false; choose.disabled = false; notice.replaceChildren(errorBanner(e)); return; }
    busy = false; choose.disabled = false;
    if (!alive()) return;
    if (pr.problems && pr.problems.length) { problem(pr.problems.length > 1 ? 'This file cannot be used' : (PROBLEM_TITLE[pr.problems[0].code] || 'This file cannot be used'), pr.problems.map((x) => x.message).join(' ')); return; }
    const v = pr.video || {};
    const row = (k, val) => h('div', { class: 'mrow' }, h('span', null, k), h('span', { class: 'ca-data' }, val));
    const est = pr.estimate;
    const start = btn('Start processing', { testid: 'start-upload', onClick: () => send(file) });
    const back = btn('Choose another', { kind: 'ghost', testid: 'cancel-upload', onClick: () => { notice.replaceChildren(); choose.focus(); } });
    notice.replaceChildren(h('div', { class: 'ca-panel', 'data-testid': 'confirm-upload', role: 'region', 'aria-label': 'Ready to process' },
      h('div', { class: 'ca-panel__head' }, label('Ready to process'), pill(file.name, 'ca-tag--off')),
      row('Size', fmtBytes(pr.size_bytes)), row('Length', fmtSeconds(v.duration_s)), row('Frames', fmtNum(v.n_frames, 0)), row('Picture', v.width && v.height ? `${v.width} \u00d7 ${v.height}` : '\u2014'),
      h('div', { class: 'mrow', 'data-testid': 'estimate' }, h('span', null, 'Processing time'),
        h('span', { class: 'ca-data' }, est ? `About ${est.text} (estimate)` : 'No estimate for this clip')),
      est ? h('p', { class: 'ca-label', style: 'margin-top:8px' }, est.note) : null,
      h('div', { class: 'ca-row', style: 'margin-top:16px' }, start, back)));
    start.focus();
  }

  async function send(file) {
    if (busy) return; busy = true; choose.disabled = true;
    notice.replaceChildren(h('div', { class: 'ca-stack' }, h('span', { class: 'ca-data' }, `Uploading ${file.name}`), progress(0.15, 'Uploading')));
    try { const r = await api.uploadClip(file); location.hash = `#/clips/${r.id}`; }
    catch (e) {
      busy = false; choose.disabled = false;
      notice.replaceChildren(e.code === 'sex_required' ? refusal() : PROBLEM_TITLE[e.code] ? banner('error', PROBLEM_TITLE[e.code], e.message) : errorBanner(e));
    }
  }

  const checks = panel('Checks', pill('Run after upload', 'ca-tag--off'),
    ...CHECKS.map((c, i) => h('div', { style: `display:flex;justify-content:space-between;padding:14px 0;${i < CHECKS.length - 1 ? 'border-bottom:1px solid var(--line)' : ''}` }, h('span', null, c), h('span', { class: 'ca-data muted' }, '\u2014'))),
    h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'None of the checks stops a clip. Only a file that cannot be read, or one over the size or length limit, is refused.'));

  el.replaceChildren(
    h('section', { style: 'padding:48px 0 48px' }, h('p', { class: 'ca-label', style: 'margin-bottom:24px' }, 'Fixed camera \u00b7 one climber'), h('h1', { class: 'xl', style: 'max-width:900px' }, 'Analyse a bouldering clip.')),
    sexNotice || '',          // native replaceChildren writes null as the text "null" (phase 6 audit)
    h('div', { class: 'cols', style: 'align-items:stretch' }, zone, h('div', { style: 'flex:1 1 320px;min-width:0' }, checks)),
    notice,
    h('section', { class: 'inv', 'data-testid': 'filming', style: 'margin-top:64px;padding:0 32px' }, h('div', { class: 'cols', style: 'padding:64px 0;gap:48px' },
      h('div', { style: 'flex:1 1 260px' }, label('Filming')), h('div', { style: 'flex:2 1 520px;min-width:0' }, guideItems(),
        h('p', { style: 'margin:24px 0 0' }, h('a', { href: '#/method', 'data-testid': 'guide-link' }, 'Full filming guide on the Method page'))))));

  let seen = false; try { seen = localStorage.getItem(SEEN) === '1'; } catch (e) { /* ignore */ }
  if (!seen) {
    // job 9 (D-101): the guide of docs/FILMING_GUIDE.md, without its session list (that is on the Method page); it scrolls
    // inside the dialog, so the button stays on the screen
    const g = await loadGuide();
    if (!alive()) return;
    const body = g.fallback ? h('div', null, ...guideItems())
      : h('div', { class: 'ca-stack', style: 'gap:16px;max-height:60vh;overflow:auto', tabindex: '0', role: 'region', 'aria-label': 'Filming guide text', 'data-testid': 'guide-body' },
        ...guideNodes(g, { only: (sec) => sec.kind !== 'checklist' }), h('p', { class: 'muted', style: 'margin:0' }, 'The full guide, with a list for a test filming session, is on the Method page.'));
    await infoDialog({ kicker: 'Before you film', title: g.title || 'Filming guide', body });
    try { localStorage.setItem(SEEN, '1'); } catch (e) { /* ignore */ }
  }
}
