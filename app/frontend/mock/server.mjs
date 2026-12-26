// Mock API for the front end: implements app/CONTRACT.md section 8 with synthetic data, and serves the front end
// from "/". Start:  node app/frontend/mock/server.mjs [--port 4173] [--scenario seeded|empty|nosex|holds]
// State is in memory. POST /__mock/reset?scenario=... resets it (used by the tests). No dependencies.
// The sample video is made at start-up with ffmpeg into app/tmp/mock/ (gitignored) and is never committed.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { makeFrames, makeMeasures, csvOf, CHECKS_OK, CHECKS_WARN, makeClimbWindow, makeReliability, makeObservations, makeComparison, makePauses, makeTips } from './synth.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const FRONT = path.resolve(here, '..');
const TMP = path.resolve(here, '../../tmp/mock');
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : d; };
const PORT = Number(arg('port', process.env.PORT || 4173));
const LATENCY = Number(arg('latency', process.env.MOCK_LATENCY_MS || 0));

// ---- synthetic media (generated, git-ignored) ----
function ensureMedia() {
  fs.mkdirSync(TMP, { recursive: true });
  const mp4 = path.join(TMP, 'play.mp4'), jpg = path.join(TMP, 'thumb.jpg');
  if (!fs.existsSync(mp4)) {
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x14181d:s=360x640:r=30:d=12',
      '-vf', "drawgrid=width=40:height=40:thickness=1:color=white@0.12,drawbox=x=0:y='t*53':w=360:h=2:color=white@0.5:t=fill",
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4]);
  }
  if (!fs.existsSync(jpg)) execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', mp4, '-frames:v', '1', '-vf', 'scale=160:-2', jpg]);
  return { mp4, jpg };
}
const media = ensureMedia();

// ---- state ----
const STAGES = [['uploaded', 'Uploaded', 0.5], ['checks', 'Checks', 1.5], ['pose', 'Pose', 5], ['measures', 'Measures', 1]];
// stands in for the 'status' fields of app/config/measure_catalogue.json (everything else: the file's value); fixture values only
const STATUS = { pelvis_speed_median: 'available', plateau_count: 'reference' };
let S;
const frameCache = new Map();
const framesFor = (variant) => { if (!frameCache.has(variant)) frameCache.set(variant, makeFrames(variant)); return frameCache.get(variant); };
const hex8 = () => crypto.randomBytes(4).toString('hex');
const now = () => Date.now();
const iso = (ms) => new Date(ms).toISOString().replace(/\.\d+Z$/, 'Z');

function newClip({ id = 'c_' + hex8(), name, ageMin = 0, variant = 0, state = 'done', warn = false, route = null, outcome = null, note = '', failure = null, speed = 1, stage = null }) {
  return { id, name, created: now() - ageMin * 60000, variant, finalState: state, warn, route_id: route, outcome, note, failure, startedAt: now(), speed, stage };
}
const hasHolds = (c) => S.holds && c.id === 'c_aaaa0001';
function reset(scenario = 'seeded') {
  S = { sex: scenario === 'nosex' ? null : 'female', clips: [], routes: [], scenario, holds: scenario === 'holds' };
  if (scenario === 'seeded' || scenario === 'nosex' || scenario === 'holds' || scenario === 'notips') {   // notips (tips job): no card fires
    S.routes = [{ id: 'r_00000001', name: 'Blue arete', grade: 4 }, { id: 'r_00000002', name: 'Overhang left', grade: null }];
    S.clips = [
      newClip({ id: 'c_aaaa0001', name: 'IMG_2412.MOV', ageMin: 30, variant: 0, route: 'r_00000001', outcome: 'topped', note: 'Clean.' }),
      newClip({ id: 'c_aaaa0002', name: 'IMG_2419.MOV', ageMin: 90, variant: 1, warn: true, route: 'r_00000001', outcome: 'not_topped' }),
      newClip({ id: 'c_aaaa0003', name: 'IMG_2420.MOV', ageMin: 150, variant: 2, route: 'r_00000001', outcome: 'not_sure' }),
      newClip({ id: 'c_aaaa0004', name: 'IMG_2421.MOV', ageMin: 200, state: 'failed', failure: { stage: 'checks', message: 'The file could not be read.' } }),
      newClip({ id: 'c_aaaa0005', name: 'IMG_2430.MOV', ageMin: 1, variant: 1, speed: 0.04, state: 'done' }), // runs slowly so tests can watch it
    ];
  }
}
reset('seeded');

// A job's progress is a function of time since it started; this stands in for the back end's job runner.
function view(c) {
  const total = STAGES.reduce((a, s) => a + s[2], 0) / c.speed;
  let state = c.finalState, progress = 1, stage = null, stageStatus = {};
  if (c.finalState === 'failed') {
    state = 'failed'; progress = 0.2; stage = c.failure.stage;
    STAGES.forEach(([id], i) => { stageStatus[id] = i < 1 ? 'done' : id === c.failure.stage ? 'failed' : 'wait'; });
  } else if (c.runsFrom !== undefined || c.speed !== 1 || c.fresh) {
    const el = (now() - c.startedAt) / 1000;
    if (c.queuedUntil && now() < c.queuedUntil) { state = 'queued'; progress = 0; STAGES.forEach(([id]) => { stageStatus[id] = id === 'uploaded' ? 'done' : 'wait'; }); stage = 'checks'; }
    else if (el >= total) { state = 'done'; progress = 1; STAGES.forEach(([id]) => { stageStatus[id] = 'done'; }); }
    else {
      state = 'running'; progress = el / total; let acc = 0;
      for (const [id, , d] of STAGES) { const dd = d / c.speed; stageStatus[id] = el >= acc + dd ? 'done' : el >= acc ? 'run' : 'wait'; if (stageStatus[id] === 'run') stage = id; acc += dd; }
    }
  } else STAGES.forEach(([id]) => { stageStatus[id] = 'done'; });
  const stages = STAGES.map(([id, labelText, d]) => ({ id, label: labelText, status: stageStatus[id], seconds: stageStatus[id] === 'done' ? d : null }));
  // the stand-in hold data exists only in the 'holds' scenario, for c_aaaa0001 (its holds_route stage is 'done'); otherwise
  // every clip is 'skipped', as in the real app with the five hold settings unset
  const hd = hasHolds(c) && state === 'done';
  stages.push({ id: 'holds_route', label: 'Holds and route', status: hd ? 'done' : 'skipped', seconds: hd ? 1 : null });
  return { state, progress: +progress.toFixed(3), stage: state === 'done' ? null : stage, stages };
}
const startJob = (c, speed = 1) => { Object.assign(c, { fresh: true, startedAt: now(), speed, finalState: 'done', failure: null, queuedUntil: now() + 600 }); };
// make the seeded "running" clip actually run
reset.afterSeed = () => { const c = S.clips.find((x) => x.id === 'c_aaaa0005'); if (c) { c.fresh = true; c.startedAt = now(); c.speed = 0.04; } };
reset.afterSeed();

function clipJson(c) {
  const v = view(c), f = framesFor(c.variant);
  return {
    schema_version: '0.1', id: c.id, source: 'synthetic', original_filename: c.name, created_at: iso(c.created),
    state: v.state, stage: v.stage, progress: v.progress, stages: v.stages, failure: v.state === 'failed' ? c.failure : null,
    video: v.state === 'done' ? { width: f.width, height: f.height, fps: f.fps, n_frames: f.n_frames, duration_s: +(f.n_frames / f.fps).toFixed(2), rotation_deg_applied: 90, codec_in: 'hevc', coordinate_space: 'upright_pixels' }
      : { width: null, height: null, fps: null, n_frames: null, duration_s: null, rotation_deg_applied: null, codec_in: null, coordinate_space: 'upright_pixels' },
    settings_used: { sex: S.sex || 'female', preset: 'yolov8l-pose-gate0.5', threshold_z: 1.0, min_state_duration_s: 0.2, tier2_mirror: false,
      pelvis_plateau: { displacement_torso: 0.35, min_duration_s: 3 }, decisions: ['D-004a', 'D-026', 'D-035', 'D-036', 'D-050', 'D-051', 'D-060'] },
    attempt: { route_id: c.route_id, outcome: c.outcome, note: c.note },
    software: { git_commit: 'mock', python: 'n/a', packages: {} }, timings_s: {},
  };
}
const checksOf = (c) => (view(c).state === 'done' || view(c).state === 'running' ? (c.warn ? CHECKS_WARN() : CHECKS_OK()) : []);
const warnCount = (c) => checksOf(c).filter((x) => x.result === 'warn').length;

// ---- http helpers ----
const send = (res, status, body, headers = {}) => {
  const isBuf = Buffer.isBuffer(body) || typeof body === 'string';
  res.writeHead(status, { 'Content-Type': isBuf ? (headers['Content-Type'] || 'text/plain') : 'application/json', 'Cache-Control': 'no-store', ...headers });
  res.end(body === undefined || body === null ? '' : isBuf ? body : JSON.stringify(body));
};
const err = (res, status, code, message) => send(res, status, { error: { code, message } });
const readBody = (req) => new Promise((ok) => { const ch = []; req.on('data', (d) => ch.push(d)); req.on('end', () => ok(Buffer.concat(ch))); });
const jsonBody = async (req) => { try { return JSON.parse((await readBody(req)).toString() || '{}'); } catch { return null; } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function serveFile(req, res, file, type) {
  const stat = fs.statSync(file);
  const range = req.headers.range && /bytes=(\d*)-(\d*)/.exec(req.headers.range);
  if (range) {
    const start = range[1] ? Number(range[1]) : 0, end = range[2] ? Number(range[2]) : stat.size - 1;
    res.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${start}-${end}/${stat.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': end - start + 1 });
    fs.createReadStream(file, { start, end }).pipe(res);
  } else {
    res.writeHead(200, { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Content-Length': stat.size });
    fs.createReadStream(file).pipe(res);
  }
}

const find = (id) => S.clips.find((c) => c.id === id);
// hold layer stand-in (contract 0.2.0): hand-written polygons for c_aaaa0001 only; every other clip answers 409, as the
// real server does while the five settings are unset. Synthetic, exploratory, no accuracy meaning.
const SQ = (cx, cy, r) => [[cx - r, cy - r], [cx + r, cy - r], [cx + r, cy + r], [cx - r, cy + r]];
const MOCK_HOLDS = { schema_version: '0.2', exploratory: true, layout_source: 'merge', frame_index: 0, coordinate_space: 'upright_pixels',
  holds: [[0, 'hold', 120, 500], [1, 'hold', 240, 420], [2, 'hold', 150, 300], [3, 'volume', 260, 200], [4, 'hold', 90, 140]].map(([id, cls, x, y]) => ({ id, class: cls, polygon: SQ(x, y, 22), centroid: [x, y], conf: 0.9 })) };
const MOCK_ROUTE0 = { schema_version: '0.2', exploratory: true, status: 'ok', start_holds: [0], route_hold_ids: [0, 2, 4], finish_hold: 4, progress_holds: [4, 2, 0], furthest_hold: 4 };
const MOCK_CONTACTS = [{ hold_id: 0, limb: 'left_wrist', class: 'hold', start_frame: 0, end_frame: 40, start_s: 0, duration_s: 1.6, provenance: 'observed' }, { hold_id: 2, limb: 'right_wrist', class: 'hold', start_frame: 30, end_frame: 90, start_s: 1.2, duration_s: 2.4, provenance: 'filled' }];
const routeView = (c) => { const k = c.routeCorr; const found = MOCK_ROUTE0.route_hold_ids; const ids = k ? [...found.filter((i) => !k.remove.includes(i)), ...k.add.filter((i) => !found.includes(i))].sort((a, b) => a - b) : found;
  return { ...MOCK_ROUTE0, found_route_hold_ids: found, found_start_holds: MOCK_ROUTE0.start_holds, route_hold_ids: ids, corrected: !!k, correction: k || null }; };
// a one-page synthetic PDF (text "Mock report"); the real one is built by app/backend/pdf_report.py
const MOCK_PDF = Buffer.from('%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 100]/Contents 4 0 R/Resources<</Font<</F1<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj 4 0 obj<</Length 44>>stream\nBT /F1 12 Tf 20 50 Td (Mock report) Tj ET\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n', 'latin1');
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.woff2': 'font/woff2', '.txt': 'text/plain' };
const sizes = () => { const n = S.clips.length, vid = fs.statSync(media.mp4).size; return { used_bytes: n * (vid + 120000), videos_bytes: n * vid, results_bytes: n * 120000 }; };

async function api(req, res, url) {
  const p = url.pathname.replace(/^\/api/, ''), m = req.method;
  let g;
  if (LATENCY) await sleep(LATENCY);
  if (p === '/settings') {
    const out = () => ({ schema_version: '0.1', sex: S.sex, ...(S.obs === false ? { show_observations: false } : {}) });
    if (m === 'GET') return send(res, 200, out());
    if (m === 'PUT') { const b = await jsonBody(req);
      if (b && 'show_observations' in b) { if (typeof b.show_observations !== 'boolean') return err(res, 400, 'bad_request', 'show_observations must be true or false.'); S.obs = b.show_observations; if (!('sex' in b)) return send(res, 200, out()); }
      if (!b || !['male', 'female', null].includes(b.sex)) return err(res, 400, 'bad_request', 'Sex must be male or female.'); S.sex = b.sex; return send(res, 200, out()); }
  }
  if (p === '/hold-layer' && m === 'GET') return send(res, 200, { enabled: false, exploratory: true, unset_params: ['contact_margin_sqrt_area', 'min_contact_duration_s', 'second_start_window_s', 'colour_cutoff_delta_e', 'cluster_radius_k'], params: {} });
  if (p === '/limits' && m === 'GET') {
    const L = JSON.parse(fs.readFileSync(path.resolve(here, '../../config/limits.json'), 'utf8'));
    return send(res, 200, { max_file_bytes: L.max_file_mb * 1e6, max_file_text: `${L.max_file_mb} MB`, max_duration_s: L.max_duration_s, max_duration_text: `${L.max_duration_s / 60} min`, provisional: !!L.provisional });
  }
  if (p === '/clips/probe' && m === 'POST') { // synthetic facts; a part whose type is not video/* is "unreadable"
    const raw = (await readBody(req)).toString('latin1');
    const name = (/filename="([^"]*)"/.exec(raw) || [])[1] || 'clip';
    const type = (/filename="[^"]*"\r\nContent-Type: ([^\r\n]*)/i.exec(raw) || [])[1] || '';
    if (!/^video\//.test(type)) return send(res, 200, { filename: name, size_bytes: raw.length, video: null, problems: [{ code: 'unreadable', message: 'This file could not be read as a video. Choose an MP4 or MOV video file.' }], estimate: null });
    return send(res, 200, { filename: name, size_bytes: raw.length, video: { width: 1080, height: 1920, fps: 30, duration_s: 12.07, n_frames: 362, codec: 'hevc' }, problems: [],
      estimate: { low_s: 110, high_s: 140, label: 'estimate', text: '1 min 50 s to 2 min 20 s', same_resolution_as_timed: true, note: 'Synthetic (mock API).' } });
  }
  if (p === '/clips' && m === 'POST') {
    await readBody(req); // the file is discarded: the mock makes synthetic output
    if (!S.sex) return err(res, 409, 'sex_required', 'Set sex in Settings before uploading.');
    const c = newClip({ name: 'upload-' + hex8() + '.mp4', variant: S.clips.length % 3 });
    startJob(c, 1); c.name = 'Uploaded clip ' + (S.clips.length + 1); S.clips.unshift(c);
    return send(res, 202, { id: c.id });
  }
  if (p === '/clips' && m === 'GET') {
    return send(res, 200, S.clips.slice().sort((a, b) => b.created - a.created).map((c) => { const v = view(c), f = framesFor(c.variant);
      return { id: c.id, original_filename: c.name, created_at: iso(c.created), state: v.state, stage: v.stage, progress: v.progress,
        duration_s: v.state === 'done' ? +(f.n_frames / f.fps).toFixed(2) : null, route_id: c.route_id, outcome: c.outcome, warnings_count: warnCount(c),
        thumb_url: v.state === 'done' || v.state === 'running' ? `/api/clips/${c.id}/thumb` : null }; }));
  }
  if (p === '/clips' && m === 'DELETE') { if (url.searchParams.get('confirm') !== 'delete-all') return err(res, 400, 'confirm_required', 'Add confirm=delete-all.'); S.clips = []; S.routes = []; return send(res, 200, { deleted: true }); }
  if ((g = p.match(/^\/clips\/([^/]+)(?:\/(.+))?$/))) {
    const c = find(g[1]), sub = g[2];
    if (!c) return err(res, 404, 'not_found', 'No such clip.');
    const v = view(c);
    if (!sub) {
      if (m === 'GET') return send(res, 200, { clip: clipJson(c), checks: checksOf(c), measures: v.state === 'done' ? makeMeasures(framesFor(c.variant), STATUS) : null });
      if (m === 'DELETE') { S.clips = S.clips.filter((x) => x !== c); return send(res, 200, { deleted: true }); }
      if (m === 'PATCH') {
        const b = await jsonBody(req); if (!b) return err(res, 400, 'bad_request', 'Invalid JSON.');
        if ('route_id' in b) { if (b.route_id !== null && !S.routes.some((r) => r.id === b.route_id)) return err(res, 404, 'route_not_found', 'No such route.'); c.route_id = b.route_id; }
        if ('outcome' in b) { if (![null, 'topped', 'not_topped', 'not_sure'].includes(b.outcome)) return err(res, 400, 'bad_outcome', 'Outcome is not valid.'); c.outcome = b.outcome; }
        if ('note' in b) c.note = String(b.note).slice(0, 2000);
        return send(res, 200, clipJson(c));
      }
    }
    if (['holds', 'route', 'contacts', 'reference-frame', 'route/correction'].includes(sub)) {
      if (!hasHolds(c) || v.state !== 'done') return err(res, 409, 'not_available', 'Holds and route were not found for this clip. The hold layer is switched off until its five settings are set.');
      if (sub === 'holds' && m === 'GET') return send(res, 200, MOCK_HOLDS);
      if (sub === 'route' && m === 'GET') return send(res, 200, routeView(c));
      if (sub === 'contacts' && m === 'GET') return send(res, 200, { exploratory: true, contacts: MOCK_CONTACTS });
      if (sub === 'reference-frame' && m === 'GET') return serveFile(req, res, media.jpg, 'image/jpeg');
      if (sub === 'route/correction' && m === 'PUT') { const b = await jsonBody(req); const ok = (a) => Array.isArray(a) && a.every((i) => MOCK_HOLDS.holds.some((x) => x.id === i)); if (!b || !ok(b.add || []) || !ok(b.remove || [])) return err(res, 400, 'bad_request', 'Not hold ids.'); c.routeCorr = { add: b.add || [], remove: b.remove || [], start_holds: null }; return send(res, 200, routeView(c)); }
      if (sub === 'route/correction' && m === 'DELETE') { c.routeCorr = null; return send(res, 200, routeView(c)); }
    }
    if (sub === 'cancel' && m === 'POST') { if (!['queued', 'running'].includes(v.state)) return err(res, 409, 'not_running', 'Only a queued or running clip can be cancelled. Delete it instead.'); S.clips = S.clips.filter((x) => x !== c); return send(res, 200, { id: c.id, cancelled: true, deleted: true }); }
    if (sub === 'retry' && m === 'POST') { if (v.state !== 'failed') return err(res, 409, 'not_failed', 'Only a failed clip can be retried.'); startJob(c, 1); return send(res, 202, { id: c.id }); }
    if (sub === 'frames' && m === 'GET') {
      if (v.state !== 'done') return err(res, 409, 'not_ready', 'The clip is not processed yet.');
      const f = framesFor(c.variant);
      if (url.searchParams.get('format') === 'csv') return send(res, 200, csvOf(f), { 'Content-Type': 'text/csv' });
      return send(res, 200, { fps: f.fps, n_frames: f.n_frames, columns: f.columns });
    }
    if (sub === 'climb-window' && m === 'GET') { if (v.state !== 'done') return err(res, 409, 'not_ready', 'The clip is not done yet. Wait until processing has finished.'); return send(res, 200, makeClimbWindow(framesFor(c.variant), c.variant)); }
    if (sub === 'observations' && m === 'GET') { if (v.state !== 'done') return err(res, 409, 'not_ready', 'The clip is not done yet. Wait until processing has finished.');
      const f = framesFor(c.variant); return send(res, 200, { exploratory: true, show: S.obs !== false, ...makeObservations(f, makeReliability(f, checksOf(c)), checksOf(c)) }); }
    if (sub === 'pauses' && m === 'GET') { if (v.state !== 'done') return err(res, 409, 'not_ready', 'The clip is not done yet. Wait until processing has finished.'); return send(res, 200, makePauses(framesFor(c.variant))); }
    if (sub === 'tips' && m === 'GET') { if (v.state !== 'done') return err(res, 409, 'not_ready', 'The clip is not done yet. Wait until processing has finished.');
      // the comparison form of R1 uses the latest other done attempt on the same route, as the real server does
      const o = c.route_id ? S.clips.filter((x) => x.id !== c.id && x.route_id === c.route_id && view(x).state === 'done').sort((a, b) => b.created - a.created)[0] : null;
      const other = o ? { id: o.id, name: `${o.name} (${iso(o.created).slice(0, 10)})`, count: makePauses(framesFor(o.variant)).count } : null;
      return send(res, 200, { ...makeTips(framesFor(c.variant), checksOf(c), other, S.scenario === 'notips'), show: S.obs !== false }); }
    if (sub === 'reliability' && m === 'GET') { if (v.state !== 'done') return err(res, 409, 'not_ready', 'The clip is not done yet. Wait until processing has finished.'); return send(res, 200, makeReliability(framesFor(c.variant), checksOf(c))); }
    if (sub === 'video' && m === 'GET') return serveFile(req, res, media.mp4, 'video/mp4');
    if (sub === 'thumb' && m === 'GET') return serveFile(req, res, media.jpg, 'image/jpeg');
    if (sub === 'export/csv' && m === 'GET') return send(res, 200, csvOf(framesFor(c.variant)), { 'Content-Type': 'text/csv', 'Content-Disposition': `attachment; filename="${c.id}_frames.csv"` });
    if (sub === 'export/overlay' && m === 'GET') return err(res, 501, 'not_implemented', 'This export is not built yet.');
    if (sub === 'export/pdf' && m === 'GET') return send(res, 200, MOCK_PDF, { 'Content-Type': 'application/pdf', 'Content-Disposition': `attachment; filename="${c.id}_report.pdf"` });
  }
  if (p === '/routes' && m === 'GET') return send(res, 200, S.routes.map((r) => ({ ...r, clip_ids: S.clips.filter((c) => c.route_id === r.id).map((c) => c.id) })));
  if (p === '/routes' && m === 'POST') {
    const b = await jsonBody(req);
    if (!b || typeof b.name !== 'string' || !b.name.trim()) return err(res, 400, 'bad_name', 'A route needs a name.');
    if (b.grade !== undefined && b.grade !== null && !(Number.isInteger(b.grade) && b.grade >= 0 && b.grade <= 15)) return err(res, 400, 'bad_grade', 'Grade must be 0 to 15.');
    const r = { id: 'r_' + hex8(), name: b.name.trim(), grade: b.grade ?? null }; S.routes.push(r); return send(res, 201, { ...r, clip_ids: [] });
  }
  if ((g = p.match(/^\/routes\/([^/]+)(?:\/(compare))?$/))) {
    const r = S.routes.find((x) => x.id === g[1]); if (!r) return err(res, 404, 'not_found', 'No such route.');
    if (g[2] === 'compare' && m === 'GET') {
      const ids = (url.searchParams.get('clips') || '').split(',').filter(Boolean), cl = ids.map(find);
      if (cl.some((c) => !c)) return err(res, 404, 'not_found', 'No such clip.');
      const out = { warning: 'Camera position was not checked. Compare with care.', clips: cl.map((c) => ({ id: c.id, label: c.name, outcome: c.outcome, measures: view(c).state === 'done' ? makeMeasures(framesFor(c.variant), STATUS).map(({ id, label, value, unit, status }) => ({ id, label, value, unit, status })) : [] })) };
      const uniq = [...new Set(ids)];   // job 3 (0.4.0): a whole-clip comparison when exactly two distinct done clips are asked for
      if (uniq.length === 2 && ids.length === 2 && cl.every((c) => view(c).state === 'done'))
        out.comparison = makeComparison(cl.map((c) => ({ ...c, original_filename: c.name, created_at: iso(c.created) })), out.clips);
      return send(res, 200, out);
    }
    if (m === 'PATCH') {
      const b = await jsonBody(req); if (!b) return err(res, 400, 'bad_request', 'Invalid JSON.');
      if ('name' in b) { if (typeof b.name !== 'string' || !b.name.trim()) return err(res, 400, 'bad_name', 'A route needs a name.'); r.name = b.name.trim(); }
      if ('grade' in b) { if (b.grade !== null && !(Number.isInteger(b.grade) && b.grade >= 0 && b.grade <= 15)) return err(res, 400, 'bad_grade', 'Grade must be 0 to 15.'); r.grade = b.grade; }
      return send(res, 200, { ...r, clip_ids: S.clips.filter((c) => c.route_id === r.id).map((c) => c.id) });
    }
    if (m === 'DELETE') { S.routes = S.routes.filter((x) => x !== r); S.clips.forEach((c) => { if (c.route_id === r.id) c.route_id = null; }); return send(res, 200, { deleted: true }); }
  }
  if (p === '/catalogue' && m === 'GET') {
    const cat = JSON.parse(fs.readFileSync(path.resolve(here, '../../config/measure_catalogue.json'), 'utf8'));
    cat.measures.forEach((x) => { if (STATUS[x.id]) x.status = STATUS[x.id]; });
    const g = path.resolve(here, '../../config/glossary.json');
    if (fs.existsSync(g)) cat.glossary = JSON.parse(fs.readFileSync(g, 'utf8'));
    return send(res, 200, cat);
  }
  // contract 0.3.0: version facts (mock values, labelled so)
  if (p === '/version' && m === 'GET') return send(res, 200, { app_version: '0.5.0', contract_version: '0.5.0', git_commit: 'mock', pipeline_preset: 'yolov8l-pose-gate0.5' });
  if (p === '/storage' && m === 'GET') return send(res, 200, sizes());
  return err(res, 404, 'not_found', 'No such endpoint.');
}

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  try {
    if (url.pathname === '/__mock/reset' && req.method === 'POST') { reset(url.searchParams.get('scenario') || 'seeded'); reset.afterSeed(); return send(res, 200, { scenario: S.scenario }); }
    if (url.pathname.startsWith('/api/')) return await api(req, res, url);
    let rel = decodeURIComponent(url.pathname); if (rel === '/') rel = '/index.html';
    const file = path.normalize(path.join(FRONT, rel));
    if (!file.startsWith(FRONT + path.sep) || file.startsWith(path.join(FRONT, 'mock')) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return send(res, 404, 'Not found');
    return send(res, 200, fs.readFileSync(file), { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
  } catch (e) { console.error(e); return err(res, 500, 'mock_error', String(e.message || e)); }
}).listen(PORT, '127.0.0.1', () => { reset(arg('scenario', process.env.MOCK_SCENARIO || 'seeded')); reset.afterSeed(); console.log(`mock API and front end on http://127.0.0.1:${PORT}/`); });
