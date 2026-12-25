// Reads the /frames answer (CONTRACT section 4). Missing values (null, "", NaN) are "not there": never 0.
export const JOINTS = ['nose', 'left_eye', 'right_eye', 'left_ear', 'right_ear', 'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow',
  'left_wrist', 'right_wrist', 'left_hip', 'right_hip', 'left_knee', 'right_knee', 'left_ankle', 'right_ankle'];
// [from, to, side]: l = left limb (blue), r = right limb (orange), t = trunk and head (white)
export const EDGES = [
  ['left_shoulder', 'left_elbow', 'l'], ['left_elbow', 'left_wrist', 'l'], ['left_hip', 'left_knee', 'l'], ['left_knee', 'left_ankle', 'l'],
  ['right_shoulder', 'right_elbow', 'r'], ['right_elbow', 'right_wrist', 'r'], ['right_hip', 'right_knee', 'r'], ['right_knee', 'right_ankle', 'r'],
  ['left_shoulder', 'right_shoulder', 't'], ['left_hip', 'right_hip', 't'], ['left_shoulder', 'left_hip', 't'], ['right_shoulder', 'right_hip', 't'],
  ['nose', 'left_eye', 't'], ['nose', 'right_eye', 't'], ['left_eye', 'left_ear', 't'], ['right_eye', 'right_ear', 't'],
];
// Lane names: the glossary's DRAFT plain names (app/config/glossary.json 'states', for the author to approve); the literature
// names (immobility, postural regulation, hold interaction, traction; D-003, D-035) stay in the glossary's 'technical'.
// test_wording_lint.py checks that these match the glossary.
export const STATE_LANES = [['immobility', 'Little movement'], ['postural_regulation', 'Only hips moving'], ['hold_interaction', 'Only a hand or foot moving'], ['traction', 'Hips and a hand or foot moving'], ['unknown', 'Could not judge']];

const num = (v) => (v === null || v === undefined || v === '' ? null : (Number.isFinite(Number(v)) ? Number(v) : null));

export function prepare(data) {
  const cols = data.columns || {};
  const n = data.n_frames ?? (cols.t_s ? cols.t_s.length : 0);
  const fps = data.fps;
  const col = (name) => cols[name];
  const get = (name, i) => (cols[name] ? num(cols[name][i]) : null);
  const idxAt = (t) => Math.max(0, Math.min(n - 1, Math.round(t * fps)));
  const joint = (i, j) => {
    const x = get(`${j}_x`, i), y = get(`${j}_y`, i);
    if (x === null || y === null) return null;
    const tier = cols[`${j}_tier`] ? cols[`${j}_tier`][i] : null;
    // Drawn only if there is a position (the real server writes tier 3 and 4 and the face points' empty tier without one).
    // CONTRACT 0.1.1 section 4a: tier 0 = observed, 1 to 3 = filled across a gap, 4 = unavailable, empty = a face point (not gap-filled).
    const t = tier === null || tier === undefined || tier === '' ? null : Number(tier);
    return { x, y, filled: t !== null && t >= 1 && t <= 3 };
  };
  const series = (name) => Array.from({ length: n }, (_, i) => get(name, i));
  const t = Array.from({ length: n }, (_, i) => (get('t_s', i) ?? i / fps));
  const text = (name, i) => (cols[name] ? (cols[name][i] ?? '') : '');
  // runs of one value of a text column: [{v, a, b}] frame ranges, b inclusive
  const runs = (name) => {
    const out = []; for (let i = 0; i < n; i++) { const v = text(name, i) || 'unknown'; const last = out[out.length - 1]; if (last && last.v === v) last.b = i; else out.push({ v, a: i, b: i }); }
    return out;
  };
  return { n, fps, duration: n / fps, t, get, joint, series, idxAt, runs, text, has: (name) => !!cols[name] };
}

export function ranges(flags, minGap = 0) { // contiguous true runs -> [[a, b]]
  const out = []; let a = null;
  flags.forEach((f, i) => { if (f && a === null) a = i; if (!f && a !== null) { out.push([a, i - 1]); a = null; } });
  if (a !== null) out.push([a, flags.length - 1]);
  return out;
}
