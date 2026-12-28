// Job 7 (contract 0.8.0): the Moves tab and the "Does anything need correcting?" panel of the clip review.
// Moves tab: one move list in time order from moves.py (DECISIONS.md D-072, D-073), hand rows numbered, foot rows not and
// flagged lower reliability. HIDDEN unless the Settings switch "Show hold-based results (for testing)" is on; tagged
// Exploratory and Unvalidated; never in the PDF (D-087, D-097). Hovering or focusing a row lights that hold on the video.
// Corrections: the climb start and end, the route holds, the move list (add, remove, merge; never single contacts). Kept
// apart from the app's output, marked "Corrected by you", never used as labels (D-090). Undo goes back to the app's version.
import { h } from '../dom.js';
import { api } from '../api.js';
import { label, banner, btn, seg, empty, errorBanner } from '../ui.js';
import { statusTag, pill } from '../tags.js';
import { fmtNum, NA } from '../format.js';

export const CORRECTED = 'Corrected by you';
export const corrPill = () => { const p = pill(CORRECTED, 'ca-tag--info'); p.dataset.corrected = 'true'; return p; };
export const unvalidatedPill = () => pill('Unvalidated', 'ca-tag--warn');
const CLASS = { hold: 'Hold', volume: 'Volume', descent_hold: 'Descent hold' };
const LIMBS = [['left_hand', 'Left hand'], ['right_hand', 'Right hand'], ['left_foot', 'Left foot'], ['right_foot', 'Right foot']];
const secs = (v) => (v === null || v === undefined ? NA : `${fmtNum(v, 2)} s`);
const holdName = (id, cls) => (id === null || id === undefined ? 'A hold not given' : `${CLASS[cls] || 'Hold'} ${id}`);
const lower = (t) => t.charAt(0).toLowerCase() + t.slice(1);

// "Hold 0 to hold 3"; a foot placed again on its hold; a hand not seen between two times on one hold
export function moveText(r) {
  const from = holdName(r.from_hold, r.from_class);
  if (r.kind === 'unknown_gap') return `${from}, not seen in between`;
  if (r.kind === 'foot_reset') return `${from}, placed again`;
  return `${from} to ${lower(holdName(r.to_hold, r.to_class))}`;
}

const timeInput = (name, testid, max) => h('input', { type: 'number', step: '0.01', min: '0', max: String(max), class: 'ca-input', 'aria-label': name, 'data-testid': testid, style: 'width:7em' });

// ------------------------------------------------------------------------------------------------ Moves tab
// opts: { id, getMv, player, holds, onSaved }. Returns { el, draw }.
export function movesTab({ id, getMv, player, holds, onSaved }) {
  const el = h('div', { 'data-testid': 'moves-tab' });
  let view = 'hands', editing = false, edits = null, selected = new Set();
  const msg = h('div', { 'aria-live': 'polite', 'data-testid': 'moves-msg' });
  const light = (hold) => { if (player && player.highlightHold) player.highlightHold(hold); };

  const rowsOf = (list) => (view === 'hands' ? list.filter((r) => r.is_hand) : list);
  const table = (list, { edit = false } = {}) => {
    const cols = [...(edit ? ['Select'] : []), 'Move', view === 'hands' ? 'Hand' : 'Hand or foot', 'Grasp time', 'Reach time', 'Time on the previous hold', 'Reliability'];
    const tr = (r) => {
      const state = edit ? (edits.remove.has(r.key) ? 'Removed' : edits.merge.some((g) => g.includes(r.key)) ? 'Merged' : null) : null;
      const cells = [
        edit ? h('td', { 'data-label': 'Select' }, h('input', { type: 'checkbox', 'aria-label': `Select ${moveText(r)}`, 'data-select': r.key, checked: selected.has(r.key),
          onchange: (e) => { if (e.target.checked) selected.add(r.key); else selected.delete(r.key); } })) : null,
        h('td', { 'data-label': 'Move' }, r.number ? h('span', { class: 'ca-data', 'data-testid': 'move-number' }, `${r.number}. `) : null, moveText(r),
          r.flags.includes('before_climb_start') ? h('span', { class: 'muted' }, ' (before the climb start)') : null,
          r.corrected_by_you ? h('span', null, ' ', corrPill()) : null, state ? h('span', null, ' ', pill(state, 'ca-tag--off')) : null),
        h('td', { 'data-label': view === 'hands' ? 'Hand' : 'Hand or foot' }, r.limb_name),
        h('td', { 'data-label': 'Grasp time', class: 'ca-data' }, secs(r.grasp_time_s)),
        h('td', { 'data-label': 'Reach time', class: 'ca-data' }, secs(r.reach_time_s)),
        h('td', { 'data-label': 'Time on the previous hold', class: 'ca-data' }, secs(r.time_on_previous_hold_s)),
        h('td', { 'data-label': 'Reliability', 'data-testid': 'reliability' }, r.reliability.length ? r.reliability.map((x) => x.text).join('. ') : h('span', { class: 'faint' }, 'No flag')),
      ];
      return h('tr', { tabindex: '0', 'data-testid': 'move-row', 'data-key': r.key, 'data-limb': r.limb, 'data-hold': r.to_hold ?? '', 'data-number': r.number ?? '',
        onmouseenter: () => light(r.to_hold), onmouseleave: () => light(null), onfocus: () => light(r.to_hold), onblur: () => light(null) }, cells);
    };
    return h('table', { class: 'ca-table stack', 'data-testid': edit ? 'moves-edit-table' : 'moves-table' },
      h('thead', null, h('tr', null, cols.map((c) => h('th', { scope: 'col' }, c)))), h('tbody', null, rowsOf(list).map(tr)));
  };

  const summary = (s, corrected) => {
    const top = s.top_hold || {};
    const topText = top.status === 'reached_the_top_hold' ? `Reached the top hold (hold ${top.hold_id}) at ${secs(top.time_s)}`
      : top.status === 'not_reached' ? `Did not reach the top hold (hold ${top.hold_id})` : 'No route, so no top hold';
    const st = s.climb_start || {};
    const line = (name, text, isCorr, key) => h('div', { class: 'mrow', 'data-summary': key }, h('span', null, name), h('span', { class: 'ca-data' }, text, isCorr ? h('span', null, ' ', corrPill()) : null));
    return h('div', { 'data-testid': 'moves-summary', 'data-corrected': corrected ? 'true' : null },
      line('Numbered hand moves', String(s.hand_moves), corrected && s.hand_moves !== undefined && corrected.changed, 'hand_moves'),
      line('Climb start', st.t_s === null || st.t_s === undefined ? 'Not found (no moment with both hands and both feet on holds)' : `${secs(st.t_s)} (${st.corrected_by_you ? 'set by you' : 'from the holds'})`, st.corrected_by_you, 'climb_start'),
      line('Top hold', topText, top.corrected_by_you, 'top_hold'));
  };

  function draw() {
    const mv = getMv();
    if (!mv || mv.status === 'hidden') { el.replaceChildren(); return; }
    const head = h('div', { class: 'ca-panel__head' }, label('Moves'), h('span', { class: 'ca-row', style: 'gap:6px;flex-wrap:wrap' }, statusTag('exploratory'), unvalidatedPill(), mv.corrected ? corrPill() : null));
    const note = h('p', { class: 'muted', style: 'font-size:13px;margin:0 0 8px', 'data-testid': 'moves-note' },
      'For testing. Built from the holds and contacts the app found, which have not been checked. Off for normal use until the hold check passes. Not in the PDF.');
    if (mv.status !== 'ok') { el.replaceChildren(head, note, empty('Not available', mv.reason)); return; }
    const viewSlot = h('div');
    const drawView = () => viewSlot.replaceChildren(seg([['hands', 'Hands only'], ['all', 'Hands and feet']], view, (v) => { view = v; draw(); }, { label: 'Which moves' }));
    drawView();
    viewSlot.dataset.testid = 'moves-view';
    const use = mv.corrected || mv.system;
    const parts = [head, note, viewSlot];
    if (!editing) {
      parts.push(summary(use.summary, mv.corrected ? { changed: mv.corrected.summary.hand_moves !== mv.system.summary.hand_moves } : null));
      parts.push(use.rows.length ? table(use.rows) : h('p', { class: 'muted', 'data-testid': 'moves-none' }, 'No moves were found in this clip.'));
      parts.push(h('div', { class: 'ca-row', style: 'margin-top:12px;gap:8px;flex-wrap:wrap' },
        btn('Correct the moves', { kind: 'ghost', sm: true, testid: 'moves-edit', onClick: () => { editing = true; const e = (mv.corrected && mv.corrected.edits) || {}; edits = { remove: new Set(e.remove || []), merge: (e.merge || []).map((g) => [...g]), add: [...(e.add || [])] }; selected = new Set(); draw(); } }),
        mv.corrected && mv.corrected.edits ? btn("Back to the app's moves", { kind: 'ghost', sm: true, testid: 'moves-undo', onClick: () => save(null) }) : null));
    } else {
      parts.push(h('p', { style: 'font-size:13px;margin:4px 0 8px' }, "Start from the app's moves. Tick moves, then remove them or merge moves of one hand or foot that follow each other. You can also add a move. Single contacts cannot be changed."));
      parts.push(table(mv.system.rows, { edit: true }));
      const pending = h('p', { class: 'ca-data muted', 'data-testid': 'moves-pending' }, `To remove: ${edits.remove.size}. Merges: ${edits.merge.length}. Added: ${edits.add.length}.`);
      const doRemove = () => { for (const k of selected) if (!edits.merge.some((g) => g.includes(k))) edits.remove.add(k); selected = new Set(); draw(); };
      const doMerge = () => { const g = mv.system.rows.map((r) => r.key).filter((k) => selected.has(k)); if (g.length < 2) { msg.replaceChildren(banner('warn', 'Merge', 'Tick two or more moves to merge.')); return; } g.forEach((k) => edits.remove.delete(k)); edits.merge.push(g); selected = new Set(); draw(); };
      // add a move
      const limb = h('select', { class: 'ca-select', 'aria-label': 'Hand or foot of the added move', 'data-testid': 'add-limb' }, LIMBS.map(([v, t]) => h('option', { value: v }, t)));
      const dur = player ? player.video.duration || 1e9 : 1e9;
      const rel = timeInput('Time the move starts, in seconds', 'add-release', dur), gr = timeInput('Time the hold is grasped, in seconds', 'add-grasp', dur);
      const holdSel = (name, testid) => h('select', { class: 'ca-select', 'aria-label': name, 'data-testid': testid }, h('option', { value: '' }, 'Not given'), (holds || []).filter((x) => x.class !== 'descent_hold').map((x) => h('option', { value: String(x.id) }, `${CLASS[x.class] || 'Hold'} ${x.id}`)));
      const fromSel = holdSel('Hold the move starts from', 'add-from'), toSel = holdSel('Hold the move goes to', 'add-to');
      const now = (input) => btn('Use the video time', { kind: 'ghost', sm: true, onClick: () => { if (player) input.value = (player.video.currentTime || 0).toFixed(2); } });
      const doAdd = () => {
        const a = { limb: limb.value, release_s: Number(rel.value), grasp_s: Number(gr.value), from_hold: fromSel.value === '' ? null : Number(fromSel.value), to_hold: toSel.value === '' ? null : Number(toSel.value) };
        if (rel.value === '' || gr.value === '' || !(a.grasp_s > a.release_s)) { msg.replaceChildren(banner('warn', 'Add a move', 'Give the start time and the grasp time; the grasp comes after the start.')); return; }
        edits.add.push(a); msg.replaceChildren(); draw();
      };
      parts.push(h('div', { class: 'ca-row', style: 'gap:8px;flex-wrap:wrap;margin:8px 0' },
        btn('Remove ticked moves', { kind: 'ghost', sm: true, testid: 'moves-remove', onClick: doRemove }),
        btn('Merge ticked moves', { kind: 'ghost', sm: true, testid: 'moves-merge', onClick: doMerge })), pending,
      h('div', { class: 'rv-sec', 'data-testid': 'moves-add' }, label('Add a move'),
        h('div', { class: 'ca-row', style: 'gap:8px;flex-wrap:wrap;align-items:center;margin-top:6px' }, limb,
          h('span', null, 'starts at'), rel, now(rel), h('span', null, 'grasped at'), gr, now(gr), h('span', null, 'from'), fromSel, h('span', null, 'to'), toSel,
          btn('Add', { kind: 'ghost', sm: true, testid: 'moves-add-btn', onClick: doAdd }))),
      h('div', { class: 'ca-row', style: 'gap:8px;margin-top:12px' },
        btn('Save corrections', { sm: true, testid: 'moves-save', onClick: () => save({ remove: [...edits.remove], merge: edits.merge, add: edits.add }) }),
        btn('Cancel', { kind: 'ghost', sm: true, testid: 'moves-cancel', onClick: () => { editing = false; draw(); } })));
    }
    parts.push(msg);
    el.replaceChildren(...parts);
  }

  async function save(body) {
    try {
      if (body === null || (!body.remove.length && !body.merge.length && !body.add.length)) await api.undoPart(id, 'moves');
      else await api.putMoveEdits(id, body);
      editing = false;
      await onSaved();
      msg.replaceChildren(banner('info', body === null ? 'Back to the app\u2019s moves' : 'Saved', body === null ? 'The list is the one the app found.' : 'Your corrections are saved and marked Corrected by you. The app\u2019s own list is kept.'));
    } catch (e) { msg.replaceChildren(errorBanner(e)); }
  }
  return { el, draw };
}

// ------------------------------------------------------------------------------------------------ corrections panel
// opts: { id, clip, getCorr, getMv, player, onSaved, openMoves }. Returns { el, draw, open }.
export function correctionsPanel({ id, clip, getCorr, getMv, player, onSaved, openMoves }) {
  const box = h('section', { class: 'ca-panel', hidden: true, 'data-testid': 'corrections-panel', 'aria-labelledby': 'corr-h', style: 'margin-bottom:24px' });
  const msg = h('div', { 'aria-live': 'polite', 'data-testid': 'corrections-msg' });
  const dur = clip.video.duration_s || 0;
  const opener = btn('Does anything need correcting?', { kind: 'ghost', testid: 'correct-open', onClick: () => { box.hidden = !box.hidden; opener.setAttribute('aria-expanded', String(!box.hidden)); if (!box.hidden) box.querySelector('h2').focus(); } });
  opener.setAttribute('aria-expanded', 'false'); opener.setAttribute('aria-controls', 'corrections-box');
  box.id = 'corrections-box';
  const act = async (fn, done) => { try { await fn(); await onSaved(); msg.replaceChildren(banner('info', done[0], done[1])); } catch (e) { msg.replaceChildren(errorBanner(e)); } };

  function draw() {
    const c = getCorr();
    const mv = getMv();
    if (!c) { box.replaceChildren(h('h2', { id: 'corr-h', tabindex: '-1', class: 'ca-label' }, 'Corrections'), h('p', { class: 'muted' }, 'Corrections are not available from this server.')); return; }
    const sec = (title, testid, ...body) => h('div', { class: 'rv-sec', 'data-testid': testid, style: 'margin-top:12px' }, h('div', { class: 'ca-panel__head' }, label(title)), ...body);
    // climb start and end
    const w = c.window && c.window.correction;
    const appStart = mv && mv.status === 'ok' && mv.system.summary.climb_start.t_s !== null ? mv.system.summary.climb_start.t_s : null;
    const start = timeInput('Climb start, in seconds', 'win-start', dur), end = timeInput('Climb end, in seconds', 'win-end', dur);
    if (w) { if (w.start_s !== null) start.value = w.start_s; if (w.end_s !== null) end.value = w.end_s; }
    const now = (input, testid) => btn('Use the video time', { kind: 'ghost', sm: true, testid, onClick: () => { if (player) input.value = (player.video.currentTime || 0).toFixed(2); } });
    const winSec = sec('Climb start and end', 'corr-window',
      h('p', { style: 'font-size:13px;margin:0 0 8px', 'data-testid': 'win-app' }, appStart !== null
        ? `The app's start, from the holds: ${secs(appStart)}. The app's numbers are for the whole clip.`
        : "The app has no checked start or end for this clip, so its numbers are for the whole clip. Set your own and the app also shows the measures inside your window."),
      h('div', { class: 'ca-row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, h('span', null, 'Start'), start, now(start, 'win-start-now'), h('span', null, 'End'), end, now(end, 'win-end-now'),
        btn('Save', { sm: true, testid: 'win-save', onClick: () => act(() => api.putWindow(id, { start_s: start.value === '' ? null : Number(start.value), end_s: end.value === '' ? null : Number(end.value) }), ['Saved', 'Your start and end are saved and marked Corrected by you.']) }),
        w ? btn("Back to the app's version", { kind: 'ghost', sm: true, testid: 'win-undo', onClick: () => act(() => api.undoPart(id, 'window'), ['Undone', 'The start and end are the app\u2019s again.']) }) : null),
      w ? h('p', { class: 'ca-data muted', 'data-testid': 'win-current' }, `Yours now: start ${w.start_s === null ? 'not set' : secs(w.start_s)}, end ${w.end_s === null ? 'not set' : secs(w.end_s)}. `, corrPill()) : null);
    const parts = [h('div', { class: 'ca-panel__head' }, h('h2', { id: 'corr-h', tabindex: '-1', class: 'ca-label', style: 'margin:0' }, 'Does anything need correcting?'), c.corrected ? corrPill() : null),
      h('p', { class: 'muted', style: 'font-size:13px;margin:0' }, 'Your corrections are kept apart from the app\u2019s own output, marked Corrected by you everywhere (here, in the PDF and in the exports), and never used to check the app. You can undo each one.'),
      winSec];
    if (c.can_correct.route) {
      const r = c.route;
      parts.push(sec('Route holds', 'corr-route', h('span', { class: 'ca-row', style: 'gap:6px' }, statusTag('exploratory'), unvalidatedPill()),
        h('p', { style: 'font-size:13px;margin:6px 0' }, 'Tap holds on the route screen to add them to the route or take them out.'),
        h('div', { class: 'ca-row', style: 'gap:8px' }, btn('Open the route screen', { kind: 'ghost', sm: true, href: `#/clips/${id}/route`, testid: 'corr-route-open' }),
          r ? btn("Back to the app's route", { kind: 'ghost', sm: true, testid: 'route-undo', onClick: () => act(() => api.undoPart(id, 'route'), ['Undone', 'The route is the one the app found.']) }) : null),
        r ? h('p', { class: 'ca-data muted' }, `Your route: holds ${(r.route_hold_ids || []).join(', ') || 'none'}. `, corrPill()) : null));
    }
    if (c.can_correct.moves) {
      parts.push(sec('Moves', 'corr-moves', h('span', { class: 'ca-row', style: 'gap:6px' }, statusTag('exploratory'), unvalidatedPill()),
        h('p', { style: 'font-size:13px;margin:6px 0' }, 'Add, remove or merge moves in the Moves tab.'),
        h('div', { class: 'ca-row', style: 'gap:8px' }, btn('Open the Moves tab', { kind: 'ghost', sm: true, testid: 'corr-moves-open', onClick: openMoves }),
          c.moves ? btn("Back to the app's moves", { kind: 'ghost', sm: true, testid: 'moves-undo-panel', onClick: () => act(() => api.undoPart(id, 'moves'), ['Undone', 'The moves are the ones the app found.']) }) : null)));
    }
    if (c.corrected) parts.push(h('div', { class: 'ca-row', style: 'margin-top:16px' }, btn('Undo all corrections', { kind: 'ghost', testid: 'undo-all', onClick: () => act(() => api.undoAll(id), ['Undone', 'Everything is the app\u2019s own output again.']) })));
    parts.push(msg);
    box.replaceChildren(...parts);
  }
  return { el: box, opener, draw };
}
