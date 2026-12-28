// Hidden labelling page (labelling job 6, CONTRACT 0.7.0 section 12; DECISIONS.md D-095). Reached by a direct address only
// (#/labelling); it is not in the navigation. The author marks, per clip: the climb start and end, hand and foot contacts
// (limb, a hold picked on the reference frame, start and end) and real pauses. The system's guess stays hidden until the
// author ends the first pass and asks for it; the server records that moment, and from then on every change needs a reason
// and is kept as a post hoc revision. A clip can be labelled again later; the earlier labelling is kept and not shown.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, banner, btn, seg, toggle, errorBanner, confirmDialog, empty } from '../ui.js';
import { prepare } from '../frames.js';
import { createPlayer } from '../player.js';

const SVGNS = 'http://www.w3.org/2000/svg';
const mk = (tag, attrs) => { const e = document.createElementNS(SVGNS, tag); for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v); return e; };
const LIMBS = [['left_hand', 'Left hand'], ['right_hand', 'Right hand'], ['left_foot', 'Left foot'], ['right_foot', 'Right foot']];
const LIMB_NAME = Object.fromEntries(LIMBS);
const CLASS_NAME = { hold: 'Hold', volume: 'Volume', descent_hold: 'Descent hold' };
const s2 = (v) => (v === null || v === undefined ? 'not set' : `${Number(v).toFixed(2)} s`);
const TAG_TEXT = { hit: 'found by the app', missed: 'not in the app\u2019s output', split: 'split by the app into pieces', correct: 'matches a label', extra: 'no matching label', merged: 'joins two or more labels' };
const HIDDEN_NOTE = 'Hidden labelling page. It is not in the menu and nothing on it is shown in the clip review.';

// ------------------------------------------------------------------------------------------------ list of clips
export async function renderList(el, _params, alive) {
  el.replaceChildren(pageHead('Labelling', 'Label your clips'));
  let data;
  try { data = await api.labellingClips(); } catch (e) { el.append(errorBanner(e, () => renderList(el, _params, alive))); return; }
  if (!alive()) return;
  el.append(h('div', { style: 'margin-bottom:16px' }, banner('info', 'Hidden page', HIDDEN_NOTE)),
    h('p', { class: 'ca-label', 'data-testid': 'labels-file' }, `Labels file: ${data.labels_file}`));
  if (!data.clips.length) { el.append(empty('No finished clips', 'Upload a clip and wait until it is done.')); return; }
  el.append(panel('Finished clips', null, ...data.clips.map((c) => h('div', { class: 'mrow', 'data-clip': c.id },
    h('div', null, h('div', null, c.original_filename),
      h('div', { class: 'ca-data muted' }, c.labellings.length ? c.labellings.map((l) => `${l.id}: ${l.n_contacts} contacts, ${l.n_pauses} pauses${l.guess_seen_at ? ', guess seen' : ''}`).join(' \u00b7 ') : 'Not labelled yet')),
    btn('Open', { sm: true, href: `#/labelling/${c.id}`, testid: 'open-labelling' })))));
}

// ------------------------------------------------------------------------------------------------ one clip
export async function render(el, { id }, alive) {
  el.replaceChildren(pageHead('Labelling', 'Label this clip'));
  let info, frames;
  try { [info, frames] = await Promise.all([api.labellingClip(id), api.getFrames(id)]); }
  catch (e) { el.append(errorBanner(e, () => render(el, { id }, alive))); return; }
  if (!alive()) return;
  const F = prepare(frames);
  const clip = { id, video: info.video, original_filename: info.clip };
  const fps = info.video.fps;
  let player = null;

  el.replaceChildren(pageHead(`${info.clip} \u00b7 Labelling`, 'Label this clip', btn('All clips', { kind: 'ghost', href: '#/labelling' })),
    h('div', { style: 'margin-bottom:16px' }, banner('info', 'Hidden page', HIDDEN_NOTE)));

  if (!info.current) {
    const box = h('div');
    el.append(empty('Not labelled yet', 'Start a labelling to mark the climb start and end, the contacts and the pauses.',
      btn('Start labelling', { testid: 'start-labelling', onClick: async () => {
        try { await api.startLabelling(id); render(el, { id }, alive); } catch (e) { box.replaceChildren(errorBanner(e)); } } })), box);
    return;
  }

  // working copy of the current labelling
  const L = info.current;
  const st = { start_s: L.start_s, end_s: L.end_s, contacts: (L.contacts || []).map((c) => ({ ...c })), pauses: (L.pauses || []).map((p) => ({ ...p })) };
  let dirty = false, seen = !!L.guess_seen_at, layout = info.layout && info.layout.status === 'ok' ? info.layout : null;
  let limb = 'left_hand', hold = null, cStart = null, cEnd = null, pStart = null, pEnd = null, guessView = null;
  const now = () => { const t = player ? player.video.currentTime : 0; return Math.round(t * fps) / fps; };
  const msg = h('div', { 'aria-live': 'polite', 'data-testid': 'lab-msg' });
  const touch = () => { dirty = true; saveState.textContent = 'Not saved yet'; draw(); };

  // player (skeleton off by default, so the app's points do not steer the first pass)
  const layers = { skeleton: false, com: false };
  player = createPlayer({ clip, F, layers, compact: false });
  const step = (dt) => { player.video.pause(); player.seek(player.video.currentTime + dt); };
  const nowText = h('span', { class: 'ca-data', 'data-testid': 'lab-now' });
  const tick = () => { nowText.textContent = `Now: ${now().toFixed(2)} s (frame ${Math.round(now() * fps)})`; raf = requestAnimationFrame(tick); };
  let raf = requestAnimationFrame(tick);
  const stepRow = h('div', { class: 'ca-row', style: 'margin-top:8px;flex-wrap:wrap' },
    btn('\u2212 1 s', { sm: true, kind: 'ghost', onClick: () => step(-1) }), btn('\u2212 1 frame', { sm: true, kind: 'ghost', testid: 'frame-back', onClick: () => step(-1 / fps) }),
    btn('+ 1 frame', { sm: true, kind: 'ghost', testid: 'frame-fwd', onClick: () => step(1 / fps) }), btn('+ 1 s', { sm: true, kind: 'ghost', onClick: () => step(1) }), nowText,
    h('span', { class: 'ca-row', style: 'gap:8px' }, toggle('Show skeleton', false, (on) => { layers.skeleton = on; player.refresh(); }, { showText: true, testid: 'skeleton-toggle' })));

  // climb start and end
  const timeRow = (key, label) => h('div', { class: 'mrow', 'data-field': key },
    h('div', null, h('div', null, label), h('div', { class: 'ca-data muted', 'data-testid': `${key}-value` }, s2(st[key]))),
    h('div', { class: 'ca-row' }, btn('Set to now', { sm: true, testid: `set-${key}`, onClick: () => { st[key] = now(); touch(); } }),
      btn('Go to', { sm: true, kind: 'ghost', disabled: st[key] === null, onClick: () => player.seek(st[key]) }),
      btn('Clear', { sm: true, kind: 'ghost', disabled: st[key] === null, onClick: () => { st[key] = null; touch(); } })));

  // holds on the reference frame
  const holdBox = h('div');
  const shapes = new Map();
  const drawHolds = () => {
    if (!layout) {
      const out = h('div', { 'data-testid': 'lab-msg-holds' });
      holdBox.replaceChildren(h('p', null, 'This clip has no hold layout yet. The app can find the holds once, from the clip itself; they then stay fixed for every labelling of this clip. This can take a minute.'),
        btn('Find the holds', { testid: 'find-holds', onClick: async (e) => {
          e.target.disabled = true; out.replaceChildren(banner('info', 'Working', 'Finding the holds\u2026'));
          try { layout = await api.labellingLayout(id); drawHolds(); draw(); } catch (err) { e.target.disabled = false; out.replaceChildren(errorBanner(err)); } } }), out);
      return;
    }
    const W = info.video.width, H = info.video.height;
    const img = h('img', { src: api.url(`/labelling/clips/${id}/reference-frame`), alt: 'Reference frame of the wall with the holds', style: 'width:100%;height:100%;object-fit:contain;display:block' });
    const svg = mk('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'xMidYMid meet', style: 'position:absolute;inset:0;width:100%;height:100%', 'data-testid': 'lab-hold-map', role: 'group', 'aria-label': 'Holds on the wall' });
    shapes.clear();
    for (const hd of layout.holds) {
      if (hd.class === 'descent_hold') continue;
      const poly = mk('polygon', { points: hd.polygon.map((p) => p.join(',')).join(' '), 'data-hold': hd.id, tabindex: '0', role: 'button', class: 'v-hold', 'aria-label': `${CLASS_NAME[hd.class] || hd.class} ${hd.id}` });
      const pick = () => { hold = hd.id; draw(); };
      poly.addEventListener('click', pick);
      poly.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
      shapes.set(hd.id, poly); svg.append(poly);
    }
    holdBox.replaceChildren(h('div', { class: 'stage', style: `position:relative;aspect-ratio:${W}/${H};max-height:60vh;background:var(--surface-2)` }, img, svg),
      h('p', { class: 'ca-label', style: 'margin-top:8px' }, `Holds from: ${layout.source === 'hold_layer' ? 'the hold layer of this clip' : 'the labelling layout of this clip'}. Tap a hold to pick it for the next contact.`));
  };

  // contacts and pauses
  const limbSeg = h('span');
  const contactForm = h('div', { class: 'ca-stack', 'data-testid': 'contact-form' });
  const contactList = h('div', { class: 'ca-stack', style: 'gap:0', 'data-testid': 'contact-list' });
  const pauseForm = h('div', { class: 'ca-stack', 'data-testid': 'pause-form' });
  const pauseList = h('div', { class: 'ca-stack', style: 'gap:0', 'data-testid': 'pause-list' });
  const tagOf = (kind, i) => (guessView && guessView.compare && guessView.compare[kind] && guessView.compare[kind].label_tags ? guessView.compare[kind].label_tags[i] : null);
  const tagEl = (t) => (t ? h('span', { class: 'ca-label', 'data-tag': t, style: 'margin-left:8px' }, TAG_TEXT[t] || t) : null);

  const draw = () => {
    for (const [hid, poly] of shapes) poly.setAttribute('class', hid === hold ? 'v-hold-start' : 'v-hold');
    limbSeg.replaceChildren(seg(LIMBS, limb, (v) => { limb = v || limb; draw(); }, { label: 'Limb' }));
    contactForm.replaceChildren(
      h('div', { class: 'ca-row', style: 'flex-wrap:wrap' }, limbSeg),
      h('div', { class: 'ca-data', 'data-testid': 'picked-hold' }, hold === null ? 'No hold picked' : `Hold ${hold} picked`),
      h('div', { class: 'ca-row', style: 'flex-wrap:wrap' },
        btn(`Start: ${s2(cStart)}`, { sm: true, testid: 'contact-start', onClick: () => { cStart = now(); draw(); } }),
        btn(`End: ${s2(cEnd)}`, { sm: true, testid: 'contact-end', onClick: () => { cEnd = now(); draw(); } }),
        btn('Add contact', { sm: true, testid: 'add-contact', disabled: hold === null || cStart === null || cEnd === null || cEnd <= cStart, onClick: () => {
          st.contacts.push({ limb, hold_id: hold, start_s: cStart, end_s: cEnd }); st.contacts.sort((a, b) => a.start_s - b.start_s); cStart = cEnd = null; touch(); } })),
      h('p', { class: 'ca-label' }, 'Set the start on the first frame the hand or foot is on the hold, and the end on the first frame it is off.'));
    contactList.replaceChildren(...(st.contacts.length ? st.contacts.map((c, i) => h('div', { class: 'mrow', 'data-contact': i },
      h('div', null, `${LIMB_NAME[c.limb]} \u00b7 hold ${c.hold_id} \u00b7 ${c.start_s.toFixed(2)} to ${c.end_s.toFixed(2)} s`, tagEl(tagOf('contacts', i))),
      h('div', { class: 'ca-row' }, btn('Go to', { sm: true, kind: 'ghost', onClick: () => { player.seek(c.start_s); hold = c.hold_id; draw(); } }),
        btn('Remove', { sm: true, kind: 'ghost', testid: 'remove-contact', onClick: () => { st.contacts.splice(i, 1); touch(); } })))) : [h('p', { class: 'muted' }, 'No contacts yet.')]));
    pauseForm.replaceChildren(h('div', { class: 'ca-row', style: 'flex-wrap:wrap' },
      btn(`Start: ${s2(pStart)}`, { sm: true, testid: 'pause-start', onClick: () => { pStart = now(); draw(); } }),
      btn(`End: ${s2(pEnd)}`, { sm: true, testid: 'pause-end', onClick: () => { pEnd = now(); draw(); } }),
      btn('Add pause', { sm: true, testid: 'add-pause', disabled: pStart === null || pEnd === null || pEnd <= pStart, onClick: () => {
        st.pauses.push({ start_s: pStart, end_s: pEnd }); st.pauses.sort((a, b) => a.start_s - b.start_s); pStart = pEnd = null; touch(); } })));
    pauseList.replaceChildren(...(st.pauses.length ? st.pauses.map((p, i) => h('div', { class: 'mrow', 'data-pause': i },
      h('div', null, `${p.start_s.toFixed(2)} to ${p.end_s.toFixed(2)} s`, tagEl(tagOf('pauses', i))),
      h('div', { class: 'ca-row' }, btn('Go to', { sm: true, kind: 'ghost', onClick: () => player.seek(p.start_s) }),
        btn('Remove', { sm: true, kind: 'ghost', testid: 'remove-pause', onClick: () => { st.pauses.splice(i, 1); touch(); } })))) : [h('p', { class: 'muted' }, 'No pauses yet.')]));
    timesBox.replaceChildren(timeRow('start_s', 'Climb start'), timeRow('end_s', 'Climb end'));
    reasonBox.style.display = seen ? '' : 'none';
  };

  // saving
  const saveState = h('span', { class: 'ca-data', 'data-testid': 'save-state' }, 'Saved');
  const reason = h('input', { type: 'text', class: 'ca-input', 'data-testid': 'reason', 'aria-label': 'Reason for this change', placeholder: 'Why you changed it' });
  const reasonBox = h('label', { class: 'ca-stack', style: 'gap:4px' }, h('span', { class: 'ca-label' }, 'You have seen the system\u2019s guess, so each change needs a reason. It is kept as a post hoc revision.'), reason);
  const save = async () => {
    const body = { start_s: st.start_s, end_s: st.end_s, contacts: st.contacts.map(({ limb: l, hold_id: hid, start_s: a, end_s: b }) => ({ limb: l, hold_id: hid, start_s: a, end_s: b })), pauses: st.pauses };
    if (seen) body.reason = reason.value;
    const saved = await api.saveLabelling(id, L.id, body);
    Object.assign(L, saved); dirty = false; reason.value = ''; saveState.textContent = 'Saved';
    return saved;
  };
  const saveBtn = btn('Save', { testid: 'save-labelling', onClick: async () => { try { await save(); msg.replaceChildren(banner('info', 'Saved', seen ? 'Saved. Each change is kept as a post hoc revision with your reason.' : 'Saved.')); if (seen) await showGuess(false); } catch (e) { msg.replaceChildren(errorBanner(e)); } } });

  // the system's guess
  const guessBox = h('div', { 'data-testid': 'guess' });
  const tline = (label, v) => h('div', { class: 'mrow' }, h('span', null, label), h('span', { class: 'ca-data' }, v));
  const showGuess = async (reveal) => {
    try { guessView = reveal ? await api.revealGuess(id, L.id) : await api.getGuess(id, L.id); }
    catch (e) { guessBox.replaceChildren(errorBanner(e)); return; }
    seen = true; L.guess_seen_at = guessView.labelling.guess_seen_at;
    const g = guessView.guess, cmp = guessView.compare || {};
    const timeText = (o) => (o && o.status === 'ok' ? s2(o.t_s) : (o && o.status ? o.status.replace(/_/g, ' ') : 'not available'));
    const ends = (g.end.pose_only_draft && g.end.pose_only_draft.ends) || {};
    const contacts = g.contacts.status === 'ok' ? g.contacts.events.map((c, i) => h('div', { class: 'mrow', 'data-app-contact': i },
      h('span', null, `${LIMB_NAME[c.limb] || c.limb} \u00b7 hold ${c.hold_id} \u00b7 ${c.start_s.toFixed(2)} to ${c.end_s.toFixed(2)} s`,
        tagEl(cmp.contacts && cmp.contacts.app_tags ? cmp.contacts.app_tags[i] : null)),
      btn('Go to', { sm: true, kind: 'ghost', onClick: () => player.seek(c.start_s) }))) : [h('p', { class: 'muted', 'data-testid': 'guess-contacts-na' }, g.contacts.reason || 'Not available.')];
    const spans = (g.pauses.hips_still_spans && g.pauses.hips_still_spans.spans) || [];
    const k = cmp.contacts && cmp.contacts.status === 'ok' ? cmp.contacts.groups.all.counts : null;
    guessBox.replaceChildren(
      banner('warn', 'Exploratory', 'This is the app\u2019s own output for this clip. None of it is checked; it is shown here only to find where your labels and the app differ.'),
      h('h3', { class: 'ca-label', style: 'margin:12px 0 4px' }, 'Climb start and end'),
      tline('Start, from the holds', timeText(g.start.hold_based)), tline('Start, draft from the body points only', timeText(g.start.pose_only_draft)),
      tline('End, from the holds', timeText(g.end.hold_based)),
      tline('End, draft from the body points only (A, B, C)', ['A', 'B', 'C'].map((x) => (ends[x] == null ? '\u2013' : s2(ends[x]))).join(' \u00b7 ')),
      h('h3', { class: 'ca-label', style: 'margin:12px 0 4px' }, 'Contacts'),
      k ? h('p', { class: 'ca-data', 'data-testid': 'guess-counts' }, `Your contacts: ${k.n_labelled} (found ${k.hit}, not found ${k.missed}, split ${k.split}). The app\u2019s: ${k.n_app} (matching ${k.correct}, no match ${k.extra}, joined ${k.merged}).`) : null,
      ...contacts,
      h('h3', { class: 'ca-label', style: 'margin:12px 0 4px' }, 'Hand moves'),
      tline('The app\u2019s count', g.moves.status === 'ok' ? String(g.moves.hand_moves) : 'not available'),
      cmp.moves && cmp.moves.status === 'ok' ? tline('From your contacts', String(cmp.moves.label_hand_moves)) : null,
      h('h3', { class: 'ca-label', style: 'margin:12px 0 4px' }, 'Pauses'),
      h('p', { class: 'muted' }, g.pauses.hold_based && g.pauses.hold_based.status === 'ok' ? 'From the holds.' : 'Pauses from the holds are not available. Shown instead: spans in which the hips stayed still (body points only; hidden in the review).'),
      ...(spans.length ? spans.map((p, i) => h('div', { class: 'mrow', 'data-app-pause': i }, h('span', null, `${p.start_s.toFixed(2)} to ${p.end_s.toFixed(2)} s`,
        tagEl(cmp.pauses && cmp.pauses.app_tags ? cmp.pauses.app_tags[i] : null)), btn('Go to', { sm: true, kind: 'ghost', onClick: () => player.seek(p.start_s) }))) : [h('p', { class: 'muted' }, 'None.')]));
    draw();
  };
  const revealBtn = btn('I have finished my first pass: show the system\u2019s guess', { testid: 'reveal', onClick: async () => {
    const ok = await confirmDialog({ kicker: 'System\u2019s guess', title: 'Show the system\u2019s guess?', confirmText: 'Show the guess', cancelText: 'Not yet',
      text: 'Your labels are saved first. After this, every change needs a reason and is kept as a post hoc revision. This cannot be undone for this labelling.' });
    if (!ok) return;
    try { await save(); await showGuess(true); } catch (e) { msg.replaceChildren(errorBanner(e)); }
  } });

  // a new labelling of the same clip (the earlier one is kept and not shown)
  const relabel = btn('Start a new labelling of this clip', { kind: 'ghost', testid: 'relabel', onClick: async () => {
    const ok = await confirmDialog({ kicker: 'New labelling', title: 'Label this clip again?', confirmText: 'Start', cancelText: 'Cancel',
      text: `${L.id} is kept as it is. The new labelling starts empty, and ${L.id} is not shown while you work on it.` });
    if (!ok) return;
    try { await api.startLabelling(id); render(el, { id }, alive); } catch (e) { msg.replaceChildren(errorBanner(e)); } } });

  const timesBox = h('div');
  const others = info.labellings.filter((l) => l.id !== L.id);
  el.append(h('div', { class: 'cols', style: 'align-items:flex-start' },
    h('div', { style: 'flex:2 1 480px;min-width:0' }, player.stage, player.controls, stepRow,
      panel('Holds', null, holdBox)),
    h('div', { style: 'flex:1 1 340px;min-width:0;display:flex;flex-direction:column;gap:16px' },
      panel(`Labelling ${L.id}`, saveState,
        h('p', { class: 'ca-label', 'data-testid': 'labelling-id' }, `${L.id}${others.length ? ` \u00b7 ${others.length} earlier labelling${others.length > 1 ? 's' : ''} kept, not shown` : ''}${L.prior_guess_seen ? ' \u00b7 you saw the system\u2019s guess in an earlier labelling' : ''}`),
        timesBox, h('div', { class: 'ca-row', style: 'margin-top:12px;flex-wrap:wrap' }, saveBtn, relabel), reasonBox, msg),
      panel('Contacts', null, contactForm, contactList),
      panel('Pauses', null, h('p', { class: 'ca-label' }, 'Your definition: a pause allows jitter and failed attempts; it is not a pause if a hand or foot goes to a different hold.'), pauseForm, pauseList),
      panel('System\u2019s guess', null, seen ? guessBox : h('div', null, h('p', null, 'Hidden while you do your first pass.'), revealBtn, guessBox)))));
  drawHolds(); draw();
  if (seen) await showGuess(false);
  return () => { cancelAnimationFrame(raf); player.destroy(); };
}
