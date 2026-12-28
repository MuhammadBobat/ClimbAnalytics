// Synced player: plays play.mp4 and draws the skeleton and centre of mass from the frames data on top,
// in the video's own pixel space (CONTRACT section 9). The overlay is an SVG with the video's upright size as its
// viewBox, so it lines up with the letterboxed picture exactly.
import { h } from './dom.js';
import { api } from './api.js';
import { EDGES, JOINTS, ranges } from './frames.js';
import { fmtNum } from './format.js';

const SVGNS = 'http://www.w3.org/2000/svg';
const mk = (tag, attrs) => { const e = document.createElementNS(SVGNS, tag); for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v); return e; };

// opts: {clip, F (prepared frames), layers: {skeleton, com, holds, route, contacts}, onTime(t), compact, holdData}
// holdData (CONTRACT 0.2.0, exploratory): {holds, route, contacts} or null; the three hold layers draw only when it exists.
export function createPlayer({ clip, F, layers, onTime, compact, holdData }) {
  const W = clip.video.width, H = clip.video.height;
  const video = h('video', { src: api.url(`/clips/${clip.id}/video`), playsinline: true, preload: 'auto', muted: true, 'data-testid': 'video', 'aria-label': 'Clip video' });
  video.muted = true;
  const svg = mk('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'xMidYMid meet', 'data-testid': 'overlay', 'aria-hidden': 'true' });
  const gSkel = mk('g', { 'data-layer': 'skeleton' }), gCom = mk('g', { 'data-layer': 'com' });
  const gHolds = mk('g', { 'data-layer': 'holds' }), gRoute = mk('g', { 'data-layer': 'route' }), gContacts = mk('g', { 'data-layer': 'contacts' });
  // job 7: the hold of a Moves-tab row, lit, with the rest of the picture darkened (one path: the frame minus the hold)
  const gFocus = mk('g', { 'data-layer': 'focus', 'data-testid': 'hold-focus' }); gFocus.style.display = 'none';
  const focusShade = mk('path', { 'fill-rule': 'evenodd', fill: '#000', 'fill-opacity': '0.6', 'data-testid': 'focus-shade' });
  const focusRing = mk('polygon', { fill: 'none', stroke: 'var(--viz-hold-route)', 'stroke-width': '3', 'vector-effect': 'non-scaling-stroke', 'data-testid': 'focus-ring' });
  gFocus.append(focusShade, focusRing);
  svg.append(gHolds, gRoute, gContacts, gSkel, gCom, gFocus);
  // hold layer: static polygons (holds, route) and per-frame contacts. Outline style differs, not only colour.
  const holdPoly = new Map();
  const contactsAt = [];
  if (holdData) {
    const routeIds = new Set(holdData.route.route_hold_ids || []), startIds = new Set(holdData.route.start_holds || []);
    for (const hd of holdData.holds.holds) {
      const pts = hd.polygon.map((q) => q.join(',')).join(' ');
      gHolds.append(mk('polygon', { points: pts, class: 'v-hold', 'data-hold': hd.id }));
      if (routeIds.has(hd.id)) gRoute.append(mk('polygon', { points: pts, class: startIds.has(hd.id) ? 'v-hold-start' : 'v-hold-route', 'data-route-hold': hd.id }));
      holdPoly.set(hd.id, pts);
    }
    for (const c of holdData.contacts || []) contactsAt.push(c);
  }
  const contactShapes = [];
  const lines = EDGES.map(([a, b, side]) => { const l = mk('line', { class: `v-limb v-${side}` }); l.style.display = 'none'; gSkel.append(l); return { a, b, l }; });
  const dots = JOINTS.map((j) => { const c = mk('circle', { class: 'v-joint', 'data-joint': j }); c.style.display = 'none'; gSkel.append(c); return { j, c }; });
  const comRing = mk('circle', { fill: 'none', stroke: 'var(--viz-joint)' }), comH = mk('line', { stroke: 'var(--viz-joint)' }), comV = mk('line', { stroke: 'var(--viz-joint)' });
  const comTx = mk('text', { class: 'v-tx v-tx--w' }); comTx.textContent = 'Centre of mass';   // glossary: one word per idea, no 'CoM'
  gCom.append(comRing, comH, comV, comTx); gCom.style.display = 'none'; gCom.setAttribute('data-testid', 'com-mark');
  const stage = h('div', { class: 'stage', 'data-testid': 'stage' }, video, svg);

  // sizes in screen pixels, converted to the video's pixel space
  let unit = 1;
  const restyle = () => {
    const r = stage.getBoundingClientRect(); if (!r.width) return;
    unit = 1 / Math.min(r.width / W, r.height / H);
    for (const { l } of lines) { l.style.strokeWidth = 3 * unit; }
    for (const { c } of dots) { c.setAttribute('r', 4.5 * unit); c.style.strokeWidth = 1.5 * unit; }
    comRing.setAttribute('r', 9 * unit); comRing.style.strokeWidth = 2 * unit;
    for (const l of [comH, comV]) l.style.strokeWidth = 1.5 * unit;
    comTx.style.fontSize = 10 * unit + 'px'; dirty = true;
  };
  let dirty = true, lastIdx = -1, lastT = -1, alive = true, raf = 0;
  const ro = new ResizeObserver(restyle); ro.observe(stage);

  function drawFrame(idx) {
    gHolds.style.display = layers.holds && holdData ? '' : 'none';
    gRoute.style.display = layers.route && holdData ? '' : 'none';
    gContacts.style.display = layers.contacts && holdData ? '' : 'none';
    if (layers.contacts && holdData) {
      const now = contactsAt.filter((c) => c.start_frame <= idx && idx <= c.end_frame);
      while (contactShapes.length < now.length) { const g = mk('g'); const pl = mk('polygon', { class: 'v-contact' }); const tx = mk('text', { class: 'v-tx' }); g.append(pl, tx); gContacts.append(g); contactShapes.push({ g, pl, tx }); }
      contactShapes.forEach((s, i) => {
        const c = now[i]; if (!c || !holdPoly.has(c.hold_id)) { s.g.style.display = 'none'; return; }
        s.g.style.display = ''; s.pl.setAttribute('points', holdPoly.get(c.hold_id)); s.pl.style.strokeWidth = 3;
        s.pl.style.strokeDasharray = c.provenance === 'filled' ? '2 4' : 'none';   // screen pixels (non-scaling stroke)
        const first = holdPoly.get(c.hold_id).split(' ')[0].split(',').map(Number);
        s.tx.setAttribute('x', first[0]); s.tx.setAttribute('y', first[1] - 4 * unit); s.tx.style.fontSize = 10 * unit + 'px';
        s.tx.textContent = c.limb.replace('_', ' ');
      });
    }
    gSkel.style.display = layers.skeleton ? '' : 'none';
    gCom.style.display = layers.com ? '' : 'none';
    if (layers.skeleton) {
      const pts = {}; for (const j of JOINTS) pts[j] = F.joint(idx, j);
      for (const { a, b, l } of lines) {
        const p = pts[a], q = pts[b];
        if (!p || !q) { l.style.display = 'none'; continue; }   // unknown: left out
        l.style.display = ''; l.setAttribute('x1', p.x); l.setAttribute('y1', p.y); l.setAttribute('x2', q.x); l.setAttribute('y2', q.y);
        const filled = p.filled || q.filled; l.classList.toggle('v-filled', filled);
        l.style.strokeDasharray = filled ? `${1 * unit} ${7 * unit}` : 'none';   // seen = solid, filled = dotted
      }
      for (const { j, c } of dots) {
        const p = pts[j]; if (!p) { c.style.display = 'none'; continue; }
        c.style.display = ''; c.setAttribute('cx', p.x); c.setAttribute('cy', p.y); c.classList.toggle('v-joint--filled', p.filled);
        c.style.strokeDasharray = p.filled ? `${2 * unit} ${2 * unit}` : 'none';
      }
    }
    if (layers.com) {
      const x = F.get('com_x', idx), y = F.get('com_y', idx);
      if (x === null || y === null) gCom.style.display = 'none';
      else {
        const r = 9 * unit; comRing.setAttribute('cx', x); comRing.setAttribute('cy', y);
        comH.setAttribute('x1', x - r * 1.6); comH.setAttribute('x2', x + r * 1.6); comH.setAttribute('y1', y); comH.setAttribute('y2', y);
        comV.setAttribute('y1', y - r * 1.6); comV.setAttribute('y2', y + r * 1.6); comV.setAttribute('x1', x); comV.setAttribute('x2', x);
        comTx.setAttribute('x', x + r * 1.3); comTx.setAttribute('y', y - r * 1.3);
      }
    }
  }

  // controls
  const playBtn = h('button', { class: 'ca-btn ca-btn--icon', type: 'button', 'aria-label': 'Play', 'data-testid': 'play', onclick: () => { if (video.paused) video.play().catch(() => {}); else video.pause(); } }, '\u25B6');
  const played = h('i', { class: 'ca-scrub__played', style: 'width:0%' }), head = h('i', { class: 'ca-scrub__head', style: 'left:0%' });
  const dur = clip.video.duration_s ?? F.duration;
  const bands = ranges(Array.from({ length: F.n }, (_, i) => F.text('state', i) === 'unknown')).map(([a, b]) => h('i', { class: 'ca-scrub__band', style: { left: `${(a / F.n) * 100}%`, width: `${((b - a + 1) / F.n) * 100}%` } }));
  const scrub = h('div', { class: 'ca-scrub', role: 'slider', tabindex: '0', 'aria-label': 'Position', 'aria-valuemin': 0, 'aria-valuemax': dur.toFixed(2), 'aria-valuenow': 0, 'aria-valuetext': `0.0 s of ${dur.toFixed(1)} s`, 'data-testid': 'scrub' }, bands, played, head);
  const time = h('span', { class: 'ca-data', 'data-testid': 'time' }, `0 / ${fmtNum(dur, 1)} s`);
  const controls = h('div', { class: 'ca-player' }, playBtn, scrub, time);

  const seek = (t) => { video.currentTime = Math.max(0, Math.min(dur, t)); dirty = true; };
  const atX = (e) => { const r = scrub.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * dur; };
  let down = false;
  scrub.addEventListener('pointerdown', (e) => { down = true; scrub.setPointerCapture(e.pointerId); seek(atX(e)); });
  scrub.addEventListener('pointermove', (e) => { if (down) seek(atX(e)); });
  scrub.addEventListener('pointerup', () => { down = false; });
  scrub.addEventListener('keydown', (e) => {
    const stepKey = { ArrowLeft: -1 / F.fps, ArrowRight: 1 / F.fps, ArrowDown: -1, ArrowUp: 1 }[e.key];
    if (stepKey !== undefined) { e.preventDefault(); video.pause(); seek(video.currentTime + stepKey); }
    if (e.key === ' ') { e.preventDefault(); playBtn.click(); }
  });
  video.addEventListener('play', () => { playBtn.textContent = '\u275A\u275A'; playBtn.setAttribute('aria-label', 'Pause'); });
  video.addEventListener('pause', () => { playBtn.textContent = '\u25B6'; playBtn.setAttribute('aria-label', 'Play'); });
  video.addEventListener('ended', () => { playBtn.textContent = '\u25B6'; playBtn.setAttribute('aria-label', 'Play'); });
  const failed = new Promise((ok) => video.addEventListener('error', () => ok(true), { once: true }));

  function tick() {
    if (!alive) return;
    const t = video.currentTime || 0, idx = F.idxAt(t);
    if (idx !== lastIdx || dirty) { drawFrame(idx); lastIdx = idx; dirty = false; }
    if (t !== lastT) {
      lastT = t; const pct = (t / dur) * 100;
      played.style.width = pct + '%'; head.style.left = pct + '%'; scrub.setAttribute('aria-valuenow', t.toFixed(2)); scrub.setAttribute('aria-valuetext', `${t.toFixed(1)} s of ${dur.toFixed(1)} s`);
      time.textContent = `${fmtNum(t, 1)} / ${fmtNum(dur, 1)} s`; if (onTime) onTime(t, idx);
    }
    raf = requestAnimationFrame(tick);
  }
  raf = requestAnimationFrame(tick);
  restyle();

  // job 7: light up one hold and darken the rest (null: clear). Returns false when the hold has no polygon.
  const highlightHold = (holdId) => {
    const pts = holdId === null || holdId === undefined ? null : holdPoly.get(holdId);
    if (!pts) { gFocus.style.display = 'none'; gFocus.removeAttribute('data-hold'); return false; }
    focusShade.setAttribute('d', `M0 0H${W}V${H}H0Z M${pts.split(' ').join(' L')}Z`);
    focusRing.setAttribute('points', pts);
    gFocus.dataset.hold = String(holdId); gFocus.style.display = '';
    return true;
  };
  return { stage, controls, video, seek, failed, highlightHold, refresh: () => { dirty = true; }, destroy: () => { alive = false; cancelAnimationFrame(raf); ro.disconnect(); video.pause(); video.removeAttribute('src'); video.load(); } };
}
