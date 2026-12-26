// Synthetic clip data for the mock API. Everything here is made up by a script (clip.json says "source": "synthetic").
import fs from 'node:fs';   // job 3: reads the real comparison wording and catalogue
// No real footage and no Ego-Exo4D material is used or needed.
export const JOINTS = ['nose', 'left_eye', 'right_eye', 'left_ear', 'right_ear', 'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow',
  'left_wrist', 'right_wrist', 'left_hip', 'right_hip', 'left_knee', 'right_knee', 'left_ankle', 'right_ankle'];
export const STATES = ['immobility', 'postural_regulation', 'hold_interaction', 'traction'];

const W = 360, H = 640, FPS = 30;
const ease = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
// progress up the wall 0..1: moves, then two pauses
function progressAt(t, k) {
  const a = 2.5 * k.stretch, b = 5.5 * k.stretch, c = 8 * k.stretch, d = 10 * k.stretch;
  if (t < a) return 0.35 * ease(t / a);
  if (t < b) return 0.35;
  if (t < c) return 0.35 + 0.40 * ease((t - b) / (c - b));
  if (t < d) return 0.75;
  return 0.75 + 0.25 * ease((t - d) / (12 - d));
}

const FACE = ['nose', 'left_eye', 'right_eye', 'left_ear', 'right_ear'];
export function makeFrames(variant = 0, duration = 12) {
  const k = { stretch: [1, 0.9, 1.1][variant % 3], sway: [30, 45, 22][variant % 3] };
  const n = Math.round(duration * FPS), T = 110;
  const cols = { frame_idx: [], t_s: [], climber_found: [], n_person_boxes: [], box_x1: [], box_y1: [], box_x2: [], box_y2: [] };
  for (const j of JOINTS) for (const s of ['x', 'y', 'conf', 'tier']) cols[`${j}_${s}`] = [];
  for (const c of ['com_x', 'com_y', 'pelvis_x', 'pelvis_y', 'pelvis_speed_torso_per_s', 'state', 'state_raw', 'state_unknown_reason', 'plateau']) cols[c] = [];
  const px = [], py = [], lw = [], rw = [];
  const rel = {
    nose: [0, -1.55], left_eye: [-0.05, -1.62], right_eye: [0.05, -1.62], left_ear: [-0.1, -1.58], right_ear: [0.1, -1.58],
    left_shoulder: [-0.3, -1.0], right_shoulder: [0.3, -1.0], left_hip: [-0.15, 0], right_hip: [0.15, 0],
    left_knee: [-0.22, 0.55], right_knee: [0.22, 0.55], left_ankle: [-0.25, 1.1], right_ankle: [0.25, 1.1],
  };
  for (let i = 0; i < n; i++) {
    const t = i / FPS, p = progressAt(t, k);
    const x = 180 + k.sway * Math.sin(t * 0.9 + variant) * (0.4 + p);
    const y = 540 - 340 * p;
    px.push(x); py.push(y);
    const reachL = Math.sin(t * 1.3 + variant), reachR = Math.cos(t * 1.1);
    const pos = { ...Object.fromEntries(Object.entries(rel).map(([j, [dx, dy]]) => [j, [x + dx * T, y + dy * T]])) };
    pos.left_elbow = [x - 0.55 * T, y - 1.2 * T - 0.25 * T * reachL];
    pos.right_elbow = [x + 0.55 * T, y - 1.2 * T - 0.25 * T * reachR];
    pos.left_wrist = [x - 0.5 * T, y - 1.9 * T - 0.35 * T * reachL];
    pos.right_wrist = [x + 0.5 * T, y - 1.9 * T - 0.35 * T * reachR];
    lw.push(pos.left_wrist); rw.push(pos.right_wrist);
    const found = !(i >= 200 && i < 214);
    cols.frame_idx.push(i); cols.t_s.push(+t.toFixed(4)); cols.climber_found.push(found ? 1 : 0); cols.n_person_boxes.push(found ? 1 : 0);
    cols.box_x1.push(found ? Math.round(x - 0.8 * T) : null); cols.box_y1.push(found ? Math.round(y - 2.3 * T) : null);
    cols.box_x2.push(found ? Math.round(x + 0.8 * T) : null); cols.box_y2.push(found ? Math.round(y + 1.3 * T) : null);
    for (const j of JOINTS) {
      let [jx, jy] = pos[j], tier = 0, conf = +(0.85 + 0.1 * Math.sin(i * 0.1 + j.length)).toFixed(2);
      if (!found) { cols[`${j}_x`].push(null); cols[`${j}_y`].push(null); cols[`${j}_conf`].push(null); cols[`${j}_tier`].push(null); continue; }
      if (j === 'left_wrist' && i >= 120 && i < 140) { tier = 2; conf = null; }              // filled across a gap
      if ((j === 'left_ankle' || j === 'right_ankle') && i >= 250 && i < 270) { tier = 4; conf = null; jx = null; jy = null; } // unavailable: no position (as the real server writes it)
      if (j === 'left_knee' && i >= 300 && i < 310) { tier = 3; conf = null; jx = null; jy = null; }                      // stale: no position
      if (FACE.includes(j) && i >= 60 && i < 80) { tier = null; conf = null; jx = null; jy = null; }                       // face points are not gap-filled: empty tier, no position
      cols[`${j}_x`].push(jx === null ? null : +jx.toFixed(1)); cols[`${j}_y`].push(jy === null ? null : +jy.toFixed(1));
      cols[`${j}_conf`].push(conf); cols[`${j}_tier`].push(tier);
    }
    cols.com_x.push(found ? +x.toFixed(1) : null); cols.com_y.push(found ? +(y - 0.35 * T).toFixed(1) : null);
    cols.pelvis_x.push(found ? +x.toFixed(1) : null); cols.pelvis_y.push(found ? +y.toFixed(1) : null);
  }
  // pelvis speed (torso lengths per second) from step lengths, then states and plateau stops
  const speed = px.map((_, i) => {
    if (i === 0 || (i >= 200 && i < 215)) return null;
    return Math.hypot(px[i] - px[i - 1], py[i] - py[i - 1]) * FPS / T;
  });
  for (let i = 0; i < n; i++) {
    cols.pelvis_speed_torso_per_s.push(speed[i] === null ? null : +speed[i].toFixed(4));
    let st, reason = '';
    if (speed[i] === null) { st = 'unknown'; reason = i >= 200 && i < 215 ? 'no_climber' : 'no_speed'; }
    else {
      const pm = speed[i] > 0.18;
      const dl = i > 0 ? Math.hypot(lw[i][0] - lw[i - 1][0], lw[i][1] - lw[i - 1][1]) + Math.hypot(rw[i][0] - rw[i - 1][0], rw[i][1] - rw[i - 1][1]) : 0;
      const lm = dl * FPS / T > 0.5;
      st = pm ? (lm ? 'traction' : 'postural_regulation') : (lm ? 'hold_interaction' : 'immobility');
    }
    cols.state_raw.push(st); cols.state.push(st); cols.state_unknown_reason.push(reason);
    const t = i / FPS; cols.plateau.push(((t >= 3 * k.stretch && t < 5.5 * k.stretch) || (t >= 8.2 * k.stretch && t < 10 * k.stretch)) ? 1 : 0);
  }
  return { fps: FPS, n_frames: n, width: W, height: H, columns: cols };
}

export function csvOf(frames) {
  const names = Object.keys(frames.columns);
  const rows = [names.join(',')];
  for (let i = 0; i < frames.n_frames; i++) rows.push(names.map((c) => { const v = frames.columns[c][i]; return v === null || v === undefined ? '' : v; }).join(','));
  return rows.join('\n') + '\n';
}

function median(a) { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; }
function pct(a, q) { const s = [...a].sort((x, y) => x - y); if (!s.length) return null; const p = (s.length - 1) * q, lo = Math.floor(p), hi = Math.ceil(p); return s[lo] + (s[hi] - s[lo]) * (p - lo); }

// measures.json: one measure per value of the three summary functions (ids and wording follow the contract; the
// labels here are fixture wording, not the author's reviewed labels).
export function makeMeasures(frames, status = {}) {
  const c = frames.columns, sp = c.pelvis_speed_torso_per_s.filter((v) => v !== null);
  const known = c.state.filter((s) => s !== 'unknown').length;
  const share = (s) => (known ? c.state.filter((x) => x === s).length / known : null);
  let stops = 0; for (let i = 1; i < c.plateau.length; i++) if (c.plateau[i] && !c.plateau[i - 1]) stops++;
  const mk = (id, label, value, unit, src, refs, note = '') => ({
    id, label, value: value === null ? null : +value.toFixed(4), unit, status: value === null ? 'not_available' : (status[id] || 'exploratory'),
    decision_refs: refs, source: src, note });
  const S = 'state_classifier.ClassificationResult.summary', P = 'absolute_immobility.speed_summary', Q = 'absolute_immobility.plateau_stops';
  const q = (p) => pct(sp, p), n = c.plateau.length, nPl = c.plateau.filter((v) => v).length;
  return [
    mk('state_share_immobility', 'Time in calmer moments', share('immobility'), 'share of classified frames', S, ['D-035']),
    mk('state_share_postural_regulation', 'Time in postural regulation', share('postural_regulation'), 'share of classified frames', S, ['D-035']),
    mk('state_share_hold_interaction', 'Time in hold interaction', share('hold_interaction'), 'share of classified frames', S, ['D-035']),
    mk('state_share_traction', 'Time in traction', share('traction'), 'share of classified frames', S, ['D-035']),
    mk('state_share_unknown', 'Time with unknown state', (c.state.length - known) / c.state.length, 'share of all frames', S, ['D-035'], 'Unknown frames are left out of the shares.'),
    mk('pelvis_speed_median', 'Pelvis speed, median', median(sp), 'torso lengths per second', P, ['D-036'], 'Observed steps only.'),
    mk('pelvis_speed_mean', 'Pelvis speed, mean', sp.length ? sp.reduce((x, y) => x + y, 0) / sp.length : null, 'torso lengths per second', P, ['D-036']),
    mk('pelvis_speed_p25', 'Pelvis speed, 25th percentile', q(0.25), 'torso lengths per second', P, ['D-036']),
    mk('pelvis_speed_p75', 'Pelvis speed, 75th percentile', q(0.75), 'torso lengths per second', P, ['D-036']),
    mk('pelvis_speed_p90', 'Pelvis speed, 90th percentile', q(0.9), 'torso lengths per second', P, ['D-036']),
    mk('pelvis_speed_path_over_duration', 'Pelvis speed, total path over time', null, 'torso lengths per second', P, ['D-036'], 'Could not be computed for this clip.'),
    mk('plateau_count', 'Number of pelvis stops (plateaus)', stops, 'count', Q, ['D-060']),
    mk('plateau_total_s', 'Time stopped on plateaus', nPl / frames.fps, 'seconds', Q, ['D-060']),
    mk('plateau_share_of_clip', 'Share of the clip on plateaus', nPl / n, 'share of clip', Q, ['D-060']),
  ];
}

export const CHECKS_OK = () => [
  { id: 'climber_found', label: 'Climber found', result: 'info', value: 0.96, detail: 'Climber found in 96% of frames.' },
  { id: 'second_person', label: 'Second person', result: 'ok', value: 0, detail: 'No other person box was rejected.' },
  { id: 'empty_wall_start', label: 'Empty wall at start', result: 'ok', value: null, detail: 'A person-free opening frame exists.' },
  { id: 'camera_motion', label: 'Camera motion', result: 'info', value: 0.4, detail: 'Median step 0.4 px per frame, net drift 3 px. No cut-off is set.' },
  ...INPUT_OK(),
];
// input warnings (0.3.0, CONTRACT.md section 6); synthetic values, wording as the back end writes it
const INPUT_OK = () => [
  { id: 'upright', label: 'Picture upright', result: 'ok', value: -6.0, detail: 'The climber\'s body points up the picture (about 6° from upright, over 340 frames). The picture is 1080 x 1920 pixels (taller than wide); the file\'s rotation tag (90°) was applied.' },
  { id: 'frame_rate', label: 'Frame rate', result: 'ok', value: 30, detail: '30 frames per second.' },
  { id: 'picture_size', label: 'Picture size', result: 'ok', value: 1080, detail: '1080 pixels on the short side.' },
  { id: 'clip_length', label: 'Clip length', result: 'ok', value: 12.0, detail: '12.0 s.' },
  { id: 'climber_size', label: 'Climber size', result: 'ok', value: 0.38, detail: 'The climber takes up about 38% of the picture\'s long side (middle value over the clip).' },
];
export const CHECKS_WARN = () => [
  { id: 'climber_found', label: 'Climber found', result: 'info', value: 0.9, detail: 'Climber found in 90% of frames.' },
  { id: 'second_person', label: 'Second person', result: 'warn', value: 14, detail: 'Another person box was rejected in 14 frames.' },
  { id: 'empty_wall_start', label: 'Empty wall at start', result: 'warn', value: null, detail: 'No person-free opening frame was found.' },
  { id: 'camera_motion', label: 'Camera motion', result: 'unknown', value: null, detail: 'The camera check could not run.' },
  { id: 'upright', label: 'Picture upright', result: 'warn', value: 88.0, detail: 'The climber\'s body points sideways in the picture (about 88° from upright, over 260 frames). The picture is 1920 x 1080 pixels (wider than tall); the file has no rotation tag. The video may have been filmed or saved sideways. The app was tried only on upright clips, so the results for this clip are less certain. Rotate the video so the climber is upright (for example in your phone\'s photo app), then upload it again.' },
  ...INPUT_OK().slice(1),
];

// Draft climb window (job 3, phase 2; the real one: app/backend/climb_window.py). Synthetic frame numbers: variant 2 has
// "no start" so the fallback wording can be seen; the windowed values are makeMeasures on the sliced synthetic frames.
export function makeClimbWindow(frames, variant) {
  const n = frames.n_frames, fps = frames.fps, t = (f) => (f === null ? null : +(f / fps).toFixed(3));
  const base = { draft: true, exploratory: true, n_frames: n, fps, end_text: { A: 'Highest point the hips reach', B: 'Both wrists close together near the top, held', C: 'End of the clip' },
    cutoffs: { h_off: 0.1, n_stay: 30, d_pair: 0.2, n_hold: 7, q_top: 0.1, n_ref: 30, edge_frac: 0.99 }, decision_refs: ['D-008', 'D-058'], note: null, windowed: {} };
  if (variant === 2) return { ...base, status: 'no_start', start: null, ends: { A: null, B: null, C: { frame: n - 1, t_s: t(n - 1) } }, message: 'No start was found: both feet were not in the picture long enough to find the floor. The measures use the whole clip.' };
  const s = Math.round(1.0 * fps), ends = { A: Math.round(11.2 * fps), B: Math.round(10.6 * fps), C: n - 1 };
  const slice = (a, b) => ({ ...frames, n_frames: b - a + 1, columns: Object.fromEntries(Object.entries(frames.columns).map(([k, v]) => [k, v.slice(a, b + 1)])) });
  const windowed = Object.fromEntries(Object.entries(ends).map(([k, e]) => [k, { available: true, first: s, last: e, seconds: +((e - s + 1) / fps).toFixed(2),
    measures: makeMeasures(slice(s, e)).map(({ id, value }) => ({ id, value })) }]));
  return { ...base, status: 'ok', start: { frame: s, t_s: t(s) }, ends: Object.fromEntries(Object.entries(ends).map(([k, f]) => [k, { frame: f, t_s: t(f) }])), message: null, windowed };
}

// Body points seen (job 3, phase 4; the real one: app/backend/clip_extras.reliability_view), from the synthetic tiers.
const GROUPS = [['hips', 'Hips', ['left_hip', 'right_hip']], ['shoulders', 'Shoulders', ['left_shoulder', 'right_shoulder']], ['left_hand', 'Left hand', ['left_wrist']],
  ['right_hand', 'Right hand', ['right_wrist']], ['left_foot', 'Left foot', ['left_ankle']], ['right_foot', 'Right foot', ['right_ankle']]];
export function makeReliability(frames, checks) {
  const n = frames.n_frames, fps = frames.fps, c = frames.columns, r1 = (x) => Math.round(x * 10) / 10;
  const groups = GROUPS.map(([id, name, joints]) => {
    let seen = 0, filled = 0, none = 0;
    for (let t = 0; t < n; t++) { const ts = joints.map((j) => c[`${j}_tier`][t]); if (ts.some((k) => ![0, 1, 2].includes(k))) none++; else if (ts.every((k) => k === 0)) seen++; else filled++; }
    const s = { seen: r1(seen / fps), filled: r1(filled / fps), not_estimated: r1(none / fps) };
    return { id, name, joints, frames: { seen, filled, not_estimated: none }, seconds: s,
      text: `${name}: seen ${s.seen.toFixed(1)} s (${seen} frames), filled across a gap ${s.filled.toFixed(1)} s (${filled} frames), not estimated ${s.not_estimated.toFixed(1)} s (${none} frames).` };
  });
  return { n_frames: n, fps, duration_s: r1(n / fps), groups, warnings: checks.filter((x) => x.result === 'warn').map(({ id, label }) => ({ id, label })),
    explanation: ['Seen: the pose model found the point in that frame.', 'Filled across a gap: the point was hidden for a short time, so the app drew a smooth estimate between the frames where it was seen. These frames are estimates.',
      'Not estimated: the point was hidden for too long, or the climber was not found, so the app gave no position. Moments that need such a point are left unjudged.'], decision_refs: ['D-030', 'D-035'] };
}

// Tips job (contract 0.5.0): the numbered pause list (the real one: app/backend/pauses.py), from the synthetic plateau column.
// The mock's pauses never touch, so its runs are its pauses (in the real app two pauses can touch; see pauses.py).
export function makePauses(frames) {
  const p = frames.columns.plateau, fps = frames.fps, out = [];
  for (let i = 0; i < p.length; i++) if (p[i] && (i === 0 || !p[i - 1])) { let j = i; while (j + 1 < p.length && p[j + 1]) j++;
    out.push({ n: out.length + 1, first: i, last: j, start_s: +(i / fps).toFixed(3), end_s: +((j + 1) / fps).toFixed(3), duration_s: +((j + 1 - i) / fps).toFixed(3) }); }
  return { status: 'ok', count: out.length, pauses: out, total_s: +out.reduce((a, x) => a + x.duration_s, 0).toFixed(3), stored_count: out.length,
    min_duration_s: 3, displacement_torso: 0.35, decision_refs: ['D-036', 'D-060'] };
}

// Written observations after the tips job (the real one: app/backend/observations.py; wording from the real config file):
// the numbered pause line and the "About this clip" line (only when something is wrong). Synthetic data.
const OBSW = JSON.parse(fs.readFileSync(new URL('../../config/observations.json', import.meta.url), 'utf8'));
const TIPS = JSON.parse(fs.readFileSync(new URL('../../config/tips.json', import.meta.url), 'utf8'));
const s1 = (v) => Number(v).toFixed(1);
const fill = (str, o) => str.replace(/\{(\w+)\}/g, (_, k) => (k in o ? o[k] : `{${k}}`));
export function makeObservations(frames, rel, checks) {
  const pl = makePauses(frames), ps = pl.pauses;
  const sentences = ps.length ? [{ id: 'pauses', text: ps.length === 1 ? OBSW.pauses_lead_one : fill(OBSW.pauses_lead_many, { n: ps.length }), count: ps.length,
    items: ps.map((x) => ({ n: x.n, text: fill(OBSW.pause_item, { k: x.n, start: s1(x.start_s), end: s1(x.end_s), dur: s1(x.duration_s) }), time_range_s: [x.start_s, x.end_s], jump_to_s: +x.start_s.toFixed(2) })),
    measure_ids: ['plateau_count', 'plateau_total_s'], decision_refs: ['D-036', 'D-060'], time_range_s: [ps[0].start_s, ps[ps.length - 1].end_s], jump_to_s: +ps[0].start_s.toFixed(2), status: 'exploratory' }] : [];
  const cut = OBSW.worth_mentioning.cut, n = rel.n_frames || 1;
  const parts = rel.groups.filter((g) => cut !== null && (g.frames.filled + g.frames.not_estimated) / n > cut);
  const warns = checks.filter((c) => c.result === 'warn');
  let about = null;
  if (parts.length || warns.length) {
    const bits = parts.map((g) => fill(g.frames.filled && g.frames.not_estimated ? OBSW.about_part_both : g.frames.filled ? OBSW.about_part_filled : OBSW.about_part_none,
      { part: OBSW.part_names[g.id], filled: s1(g.seconds.filled), none: s1(g.seconds.not_estimated) }));
    if (warns.length) bits.push(fill(warns.length === 1 ? OBSW.about_warnings_one : OBSW.about_warnings_many, { labels: warns.map((c) => c.label).join(', ') }));
    const end = parts.length ? ' ' + (parts.length === 1 ? OBSW.about_end : OBSW.about_end_many) : '';
    about = { id: 'about_clip', title: OBSW.about_title, text: `${OBSW.about_lead} ${bits.join('; ')}.${end}`, parts: parts.map((g) => g.id), warnings: warns.map((c) => c.id), cut, decision_refs: ['D-030', 'D-035'], status: 'exploratory' };
  }
  return { sentences, about };
}

// Things to try (the real one: app/backend/tips.py), synthetic: R1 (longest pause, with the comparison form when `other` is
// given), R15 for each input check that warned. `empty` gives no card (scenario 'notips', for the empty state).
export function makeTips(frames, checks, other, empty = false) {
  const R = Object.fromEntries(TIPS.rules.map((r) => [r.id, r])), EV = TIPS.evidence_labels, L = TIPS.labels;
  const d = frames.n_frames / frames.fps;
  const card = (rule, cardId, title, saw, tryText, limits, refs, tr, jump, ids) => ({ rule_id: rule.id, card_id: cardId, title, about: rule.about, saw, try: tryText, limits,
    evidence: { id: rule.evidence, text: EV[rule.evidence].text, note: rule.evidence_note }, status: 'exploratory', decision_refs: [...new Set(refs)].sort(),
    time_range_s: tr.map((x) => +x.toFixed(2)), jump_to_s: +jump.toFixed(2), go_to_label: fill(L.go_to, { t: s1(jump) }), measure_ids: ids, where: rule.where, beyond_floor: null, _rank: EV[rule.evidence].rank });
  const cards = [];
  if (!empty) {
    const pl = makePauses(frames);
    if (pl.count) {
      const p = pl.pauses.reduce((a, x) => (x.duration_s > a.duration_s ? x : a));
      const saw = [fill(R.R1.saw, { dur: s1(p.duration_s), t: s1(p.start_s) })];
      if (other) saw.push(fill(R.R1.compare.saw, { other: other.name, b: other.count, noun_b: other.count === 1 ? 'pause' : 'pauses', a: pl.count, d: Math.abs(pl.count - other.count) }), R.R1.compare.no_band, WORD.always[0]);
      cards.push(card(R.R1, 'R1', R.R1.title, saw, R.R1.try, R.R1.limits, R.R1.decision_refs.concat(other ? ['D-020'] : []), [p.start_s, p.end_s], p.start_s, R.R1.measures));
    }
    for (const c of checks.filter((x) => x.result === 'warn' && R.R15.items[x.id])) {
      const it = R.R15.items[c.id], v = c.value;
      const saw = fill(it.saw, { pct: Math.round(100 * v), deg: Math.round(Math.abs(v)), fps: Math.round(v), px: v, s: s1(v) });
      cards.push(card(R.R15, `R15.${c.id}`, fill(R.R15.title, { label: c.label.toLowerCase() }), [saw], it.try, it.limits, R.R15.decision_refs.concat(it.decision_refs), [0, d], 0, [`checks.${c.id}`]));
    }
  }
  const order = Object.fromEntries(TIPS.rules.map((r, i) => [r.id, i]));
  const sorted = (cs) => cs.slice().sort((a, b) => a._rank - b._rank || order[a.rule_id] - order[b.rule_id] || (a.card_id < b.card_id ? -1 : 1));
  const main = sorted(cards.filter((c) => c.where === 'main'));
  const strip = (c) => { const { _rank, ...rest } = c; return rest; };
  return { exploratory: true, title: TIPS.section_title, note: TIPS.section_note, labels: L, empty_text: TIPS.empty_text, more_label: TIPS.more_label,
    main: main.slice(0, TIPS.max_main).map(strip), more: [...main.slice(TIPS.max_main), ...sorted(cards.filter((c) => c.where !== 'main'))].map(strip),
    hidden_rules: TIPS.rules.filter((r) => r.status !== 'active').map((r) => r.id) };
}

// job 3 phase 6: a synthetic whole-clip comparison in the real shape; wording read from the real config file. No noise floor in
// the mock, so every sentence is 'no_floor' (the app does not say similar, higher or lower without one).
const WORD = JSON.parse(fs.readFileSync(new URL('../../config/comparison_wording.json', import.meta.url), 'utf8'));
const CAT = JSON.parse(fs.readFileSync(new URL('../../config/measure_catalogue.json', import.meta.url), 'utf8'));
export function makeComparison(cs, clips) {
  const nm = (c) => WORD.attempt_name.replace('{name}', c.original_filename).replace('{date}', c.created_at.slice(0, 10));
  const a = nm(cs[0]), b = nm(cs[1]);
  const f = (s, o) => s.replace(/\{(\w+)\}/g, (_, k) => o[k]);
  const val = (k, id) => (clips[k].measures.find((m) => m.id === id) || {}).value;
  const fmt = (v) => (Number.isInteger(v) ? String(v) : String(Number(v.toFixed(3))));
  const sentences = CAT.measures.filter((m) => !m.shown_with).map((m) => {
    const va = val(0, m.id), vb = val(1, m.id), u = m.unit && m.unit !== 'count' ? ' ' + m.unit : '';
    if (va == null || vb == null) return { measure_id: m.id, verdict: 'missing', text: f(WORD.missing, { label: m.label }) };
    return { measure_id: m.id, verdict: 'no_floor', text: f(WORD.no_floor, { label: m.label, a, b, va: fmt(va) + u, vb: fmt(vb) + u }) };
  });
  const warnings = cs.some((c) => c.variant === 1) ? [f(WORD.warn_camera_moved, { which: 'at least one attempt' })] : [];
  return { exploratory: true, a: { id: cs[0].id, name: a }, b: { id: cs[1].id, name: b }, always: WORD.always, intro: f(WORD.intro, { a, b }), warnings, sentences,
    noise_floor: null, decision_refs: ['D-008', 'D-020', 'D-052', 'D-054'] };
}
