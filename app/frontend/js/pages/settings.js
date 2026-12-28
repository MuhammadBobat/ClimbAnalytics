// Settings: appearance, climber profile (sex is required), storage, delete everything.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, data, seg, toggle, progress, btn, confirmDialog, banner, errorBanner } from '../ui.js';
import { pill, statusTag } from '../tags.js';
import { getTheme, setTheme } from '../theme.js';
import { fmtBytes, NA } from '../format.js';

// App version facts (GET /version, contract 0.3.0), shared with the Method page. An older server has no such endpoint:
// then every row says Not available.
export const versionRows = (v) => {
  const row = (name, val, key) => h('div', { class: 'mrow', 'data-version': key }, h('span', null, name), data(val || NA));
  return [row('App version', v && v.app_version, 'app_version'), row('Code version (git commit)', v && v.git_commit, 'git_commit'),
    row('Data contract version', v && v.contract_version, 'contract_version'), row('Pose settings for new clips', v && v.pipeline_preset, 'pipeline_preset')];
};

export async function render(el, _p, alive, notice) {
  const status = h('div', { 'aria-live': 'polite' });
  if (notice) status.append(notice);
  const body = h('div', { class: 'cols' });
  el.replaceChildren(pageHead('This machine', 'Settings and data'), status, body);

  let settings, storage, ver = null, loadErr = null;
  try { [settings, storage, ver] = await Promise.all([api.getSettings(), api.storage().catch(() => null), api.version().catch(() => null)]); }
  catch (e) { loadErr = e; }
  if (!alive()) return;
  if (loadErr) { status.replaceChildren(errorBanner(loadErr, () => render(el, _p, alive))); return; }

  const sexSlot = h('div'), profileTag = h('span');
  const drawSex = () => {
    sexSlot.replaceChildren(seg([['male', 'Male'], ['female', 'Female']], settings.sex, async (v) => {
      try { settings = await api.putSettings({ sex: v }); status.replaceChildren(); } catch (e) { status.replaceChildren(errorBanner(e)); }
      drawSex();
    }, { label: 'Sex' }));
    profileTag.replaceChildren(settings.sex ? pill('Saved', 'ca-tag--ok') : pill('Required', 'ca-tag--warn'));
  };
  drawSex();

  const dark = toggle('Dark theme', getTheme() === 'dark', (on) => setTheme(on ? 'dark' : 'light'), { showText: true });
  const sync = () => { dark.querySelector('input').checked = getTheme() === 'dark'; };
  window.addEventListener('ca-theme', sync);

  // job 3 phase 5: written observations; tips job: Things to try; tips follow-up: the written observations are gone (OD-41),
  // so the switch hides Things to try only (renamed again; the setting key stays show_observations). ON unless off
  const obs = toggle('Show Things to try', settings.show_observations !== false, async (on) => {
    try { settings = await api.putSettings({ show_observations: on }); status.replaceChildren(); } catch (e) { status.replaceChildren(errorBanner(e)); }
  }, { showText: true, testid: 'obs-toggle' });

  // job 7 (contract 0.8.0, D-087, D-097): hold-based results (the Moves tab, the hold layers, route and move corrections).
  // OFF unless switched on. For testing only: they stay off for normal use until the hold check passes.
  const holdSw = toggle('Show hold-based results (for testing)', settings.show_hold_results === true, async (on) => {
    try { settings = await api.putSettings({ show_hold_results: on }); status.replaceChildren(); } catch (e) { status.replaceChildren(errorBanner(e)); }
  }, { showText: true, testid: 'hold-toggle' });

  const col = (...k) => h('div', { style: 'flex:1 1 420px;min-width:0;display:flex;flex-direction:column;gap:24px' }, ...k);
  const row = (name, val, last) => h('div', { style: `display:flex;justify-content:space-between;padding:14px 0;${last ? '' : 'border-bottom:1px solid var(--line);'}` }, h('span', null, name), data(val));

  const storagePanel = panel('Storage', data(storage ? fmtBytes(storage.used_bytes) + ' used' : NA, 'muted'),
    storage ? progress(storage.used_bytes ? storage.videos_bytes / storage.used_bytes : 0, 'Share of the storage used by videos') : null,
    h('div', { style: 'height:8px' }),
    row('Videos', storage ? fmtBytes(storage.videos_bytes) : NA),
    row('Results and exports', storage ? fmtBytes(storage.results_bytes) : NA, true),
    h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'Bar: share of used space taken by videos'));

  const del = btn('Delete everything', { kind: 'danger', testid: 'delete-all', onClick: async () => {
    const ok = await confirmDialog({ kicker: 'Delete everything', title: 'Delete all clips and routes?', text: 'Every video, result and route is removed from this machine. This cannot be undone.', confirmText: 'Delete everything' });
    if (!ok) return;
    try { await api.deleteAll(); window.removeEventListener('ca-theme', sync); if (alive()) await render(el, _p, alive, banner('info', 'Deleted', 'All clips and routes were removed.')); }
    catch (e) { status.replaceChildren(errorBanner(e)); }
  } });

  body.append(
    col(panel('Appearance', null, dark, h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'Also in the nav bar')),
      panel('Climber profile', profileTag, h('div', { class: 'ca-field' }, label('Sex'), sexSlot),
        h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'Sets the body-mass model used for centre of mass')),
      panel('Things to try', statusTag('exploratory'), obs,
        h('p', { class: 'ca-label', style: 'margin-top:12px' }, 'Ideas to test on your next go, on the Review page and in the PDF. None of them has been checked for this app.')),
      panel('Hold-based results', h('span', { class: 'ca-row', style: 'gap:6px' }, statusTag('exploratory'), pill('Unvalidated', 'ca-tag--warn')), holdSw,
        h('p', { class: 'muted', style: 'margin-top:12px;font-size:13px', 'data-testid': 'hold-toggle-note' }, 'For testing only. Shows the Moves tab, the hold layers and the route and move corrections on the Review page. These results have not been checked, so they stay off for normal use until the hold check passes. They are never in the PDF.'))),
    col(storagePanel, panel('Data', null, h('p', { style: 'color:var(--ink-muted);margin-bottom:16px' }, 'Everything stays on this machine. Deleting cannot be undone.'), del),
      panel('About this app', null, ...versionRows(ver))));
  return () => window.removeEventListener('ca-theme', sync);
}
