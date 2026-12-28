// J5: the real server (app/start.sh), the real pose model, a 12 s cut of an own clip, driven through the browser UI.
// Checks are made from the DOM and from the data the server wrote, never by looking at video frames.
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { chromium } from 'playwright-core';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(here, '../../..');
const PORT = Number(process.env.E2E_PORT || 8797);
const BASE = `http://127.0.0.1:${PORT}`;
const WORK = process.env.E2E_WORK || path.join(REPO, 'app/tmp/e2e');   // job 6: a scratch folder outside the repo may be given
const DATA = path.join(WORK, `data_${Date.now()}`);
const SHOTS = process.env.SHOTS_DIR || path.join(os.tmpdir(), 'climbanalytics-e2e-shots');
// job 9 (D-100): the server runs with the network blocked (app/tests/offline/no_network.sh); every attempt is logged here
const GUARD_LOG = path.join(WORK, `guard_${Date.now()}.log`);
fs.mkdirSync(WORK, { recursive: true }); fs.mkdirSync(SHOTS, { recursive: true });

function sourceClip() {
  const cands = [process.env.E2E_SOURCE_CLIP, path.join(REPO, 'footage/test/IMG_2412.MOV'), path.resolve(REPO, '../ClimbAnalytics/footage/test/IMG_2412.MOV')].filter(Boolean);
  const f = cands.find((c) => fs.existsSync(c));
  if (!f) throw new Error('No own clip found. Set E2E_SOURCE_CLIP.');
  return f;
}
const J = async (p, o) => { const r = await fetch(BASE + '/api' + p, o); return { status: r.status, body: r.status === 204 ? null : await r.json().catch(() => null) }; };
const walk = (d) => (fs.existsSync(d) ? fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)])) : []);

let server, browser, CUT;
test.before(async () => {
  CUT = path.join(WORK, 'cut12.MOV');
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-ss', '0', '-t', '12', '-i', sourceClip(), '-c', 'copy', CUT]);
  server = spawn(path.join(REPO, 'app/tests/offline/no_network.sh'), [path.join(REPO, 'app/start.sh')], { env: { ...process.env, PORT: String(PORT), CLIMB_APP_DATA: DATA, CA_NET_GUARD_LOG: GUARD_LOG }, stdio: ['ignore', 'pipe', 'inherit'] });
  let up = false;
  for (let i = 0; i < 60 && !up; i++) { try { up = (await fetch(BASE + '/api/settings')).ok; } catch (e) { await new Promise((r) => setTimeout(r, 500)); } }
  assert.ok(up, 'the one-command start brought the server up');
  try { browser = await chromium.launch({ channel: 'chrome', headless: true }); } catch (e) { browser = await chromium.launch({ headless: true }); }
});
test.after(async () => { await browser?.close(); server?.kill(); });

test('start: the one command serves the front end from / and the API from /api', async () => {
  const idx = await fetch(BASE + '/');
  assert.equal(idx.status, 200); assert.match(idx.headers.get('content-type'), /text\/html/);
  assert.match(await idx.text(), /<script[^>]+src="js\/main\.js"/);
  assert.equal((await fetch(BASE + '/config.js')).status, 200);
  assert.deepEqual(Object.keys((await J('/settings')).body).sort(), ['schema_version', 'sex']);
  const cat = (await J('/catalogue')).body; assert.equal(cat.draft, true);
});

const COMBOS = [[1280, 900, 'light'], [1280, 900, 'dark'], [390, 844, 'light'], [390, 844, 'dark']];
COMBOS.forEach(([width, height, theme], n) => {
  test(`end to end at ${width} wide, ${theme}`, async () => {
    const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, acceptDownloads: true });
    let id, clipDir, saved;
    try {
      await ctx.addInitScript(([t]) => { try { localStorage.setItem('ca.theme', t); localStorage.setItem('ca.guideSeen', '1'); } catch (e) {} }, [theme]);
      const page = await ctx.newPage();
      const errors = [];
      page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
      page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
      page.on('request', (r) => { const u = new URL(r.url()); if (!['data:', 'blob:'].includes(u.protocol) && u.host !== new URL(BASE).host) errors.push('outside request: ' + r.url()); });   // job 9 (D-100)
      const shot = (name) => page.screenshot({ path: path.join(SHOTS, `e2e-${name}-${width}-${theme}.png`), fullPage: true });

      // ---- Settings: sex (no default; uploading is refused until it is set)
      await page.goto(`${BASE}/#/settings`);
      await page.locator('.ca-seg [data-value=male]').waitFor();
      assert.equal(await page.locator('html').getAttribute('data-theme'), theme);
      if (n === 0) {
        assert.equal((await J('/settings')).body.sex, null, 'sex starts unset');
        const refused = await fetch(BASE + '/api/clips', { method: 'POST', body: (() => { const f = new FormData(); f.append('file', new Blob([fs.readFileSync(CUT).subarray(0, 1000)]), 'x.mov'); return f; })() });
        assert.equal(refused.status, 409); assert.equal((await refused.json()).error.code, 'sex_required');
        assert.deepEqual(fs.existsSync(path.join(DATA, 'clips')) ? fs.readdirSync(path.join(DATA, 'clips')) : [], [], 'a refused upload creates nothing');
        await page.goto(`${BASE}/#/upload`);
        await page.locator('[data-testid=dropzone][aria-disabled=true]').waitFor();
        await page.goto(`${BASE}/#/settings`);
      }
      await page.locator('.ca-seg [data-value=male]').click();
      await page.waitForFunction(() => document.querySelector('.ca-seg [data-value=male]').getAttribute('aria-pressed') === 'true');
      assert.equal((await J('/settings')).body.sex, 'male');

      // ---- Upload through the Upload screen
      await page.goto(`${BASE}/#/upload`);
      await page.locator('[data-testid=dropzone]:not([aria-disabled=true])').waitFor();
      await page.locator('[data-testid=file-input]').setInputFiles(CUT);
      await page.locator('[data-testid=confirm-upload]').waitFor({ timeout: 60000 });     // facts and estimate first (overnight phase 3)
      assert.match(await page.locator('[data-testid=estimate]').innerText(), /\(estimate\)/);
      await page.locator('[data-testid=start-upload]').click();
      await page.waitForURL(/#\/clips\/c_[0-9a-f]{8}$/, { timeout: 60000 });
      id = page.url().match(/(c_[0-9a-f]{8})$/)[1];
      clipDir = path.join(DATA, 'clips', id);
      assert.ok(fs.existsSync(path.join(clipDir, 'clip.json')));

      // ---- Processing: the stage list is clip.json's, watched until done
      await page.locator('[data-testid=stages]').waitFor({ timeout: 30000 });
      const domStages = () => page.locator('[data-stage]').evaluateAll((a) => a.map((x) => ({ id: x.dataset.stage, status: x.dataset.status, label: x.querySelector('span').textContent })));
      let exact = 0, seen = 0, doneSeen = false;
      const t0 = Date.now();
      while (Date.now() - t0 < 20 * 60 * 1000) {
        if (await page.locator('[data-testid=stages]').count() === 0) break;                    // the page moved on to the review
        const dom = await domStages().catch(() => null);
        const api = (await J(`/clips/${id}`)).body.clip;
        if (dom && dom.length) {
          seen++;
          assert.deepEqual(dom.map((s) => [s.id, s.label]), api.stages.map((s) => [s.id, s.label]), 'stage ids and labels equal clip.json');
          if (JSON.stringify(dom.map((s) => s.status)) === JSON.stringify(api.stages.map((s) => s.status))) exact++;
          if (api.state === 'failed') assert.fail(`clip failed: ${JSON.stringify(api.failure)}`);
        }
        await page.waitForTimeout(1000);
      }
      assert.ok(seen >= 3 && exact >= 1, `processing page watched (${seen} looks, ${exact} exact status matches)`);
      await page.locator('[data-testid=chart]').waitFor({ timeout: 60000 });
      const disk = JSON.parse(fs.readFileSync(path.join(clipDir, 'clip.json'), 'utf8'));
      assert.equal(disk.state, 'done'); assert.equal(disk.stage, null);
      assert.deepEqual(disk.stages.map((s) => [s.id, s.status]), [['uploaded', 'done'], ['checks', 'done'], ['pose', 'done'], ['measures', 'done'], ['holds_route', 'skipped']]);
      assert.deepEqual(disk, (await J(`/clips/${id}`)).body.clip, 'the API serves clip.json as written');
      assert.equal(disk.source, 'upload');

      // ---- Clips list
      await page.goto(`${BASE}/#/clips`);
      await page.locator(`[data-clip=${id}]`).waitFor();
      assert.equal(await page.locator(`[data-clip=${id}]`).getAttribute('data-state'), 'done');
      assert.equal(await page.locator('[data-clip]').count(), 1);
      assert.ok((await page.locator(`[data-clip=${id}]`).innerText()).includes('cut12.MOV'));

      // ---- Review
      await page.goto(`${BASE}/#/clips/${id}`);
      await page.locator('[data-testid=chart]').waitFor();
      const fr = (await J(`/clips/${id}/frames`)).body;
      const C = fr.columns, N = fr.n_frames, W = disk.video.width, H = disk.video.height;
      assert.equal(N, disk.video.n_frames); assert.equal(C.t_s.length, N);
      const csvText = fs.readFileSync(path.join(clipDir, 'frames.csv'), 'utf8');
      assert.equal(csvText.trim().split('\n').length - 1, N, 'frames.csv has one row per frame');
      const JOINTS = Object.keys(C).filter((k) => k.endsWith('_tier')).map((k) => k.slice(0, -5));
      assert.equal(JOINTS.length, 17);
      const have = (i) => JOINTS.filter((j) => C[j + '_x'][i] !== null && C[j + '_y'][i] !== null);

      // skeleton: the joints drawn are exactly the joints with a position, each inside the video box
      const video = page.locator('[data-testid=video]');
      await video.evaluate((v) => new Promise((ok) => (v.readyState >= 1 ? ok() : v.addEventListener('loadedmetadata', () => ok(), { once: true }))));
      const firstMissing = (pred) => { for (let i = 0; i < N; i++) if (pred(i)) return i; return null; };
      const picks = [...new Set([0, 15, 60, 120, 180, 240, 300, N - 1, firstMissing((i) => have(i).length < 17), firstMissing((i) => JOINTS.some((j) => C[j + '_tier'][i] === 2))].filter((x) => x !== null))].sort((a, b) => a - b);
      let drawnTotal = 0;
      for (const k of picks) {
        await video.evaluate((v, t) => new Promise((ok) => { v.pause(); v.addEventListener('seeked', () => ok(), { once: true }); v.currentTime = t; }), k / fr.fps);
        await page.waitForTimeout(300);
        const idx = Math.max(0, Math.min(N - 1, Math.round((await video.evaluate((v) => v.currentTime)) * fr.fps)));
        const drawn = await page.locator('[data-testid=overlay] [data-joint]').evaluateAll((a) => a.filter((e) => e.style.display !== 'none').map((e) => {
          const r = e.getBoundingClientRect(), s = e.ownerSVGElement.getBoundingClientRect();
          return { j: e.dataset.joint, cx: +e.getAttribute('cx'), cy: +e.getAttribute('cy'), filled: e.classList.contains('v-joint--filled'), inside: r.x + r.width / 2 >= s.x - 1 && r.x + r.width / 2 <= s.right + 1 && r.y + r.height / 2 >= s.y - 1 && r.y + r.height / 2 <= s.bottom + 1 };
        }));
        assert.deepEqual(drawn.map((d) => d.j).sort(), have(idx).sort(), `frame ${idx}: drawn joints are the joints that have a position`);
        for (const d of drawn) {
          assert.ok(Math.abs(d.cx - C[d.j + '_x'][idx]) < 0.05 && Math.abs(d.cy - C[d.j + '_y'][idx]) < 0.05, `frame ${idx} ${d.j}: drawn where the data says`);
          assert.ok(d.cx >= 0 && d.cx <= W && d.cy >= 0 && d.cy <= H, `frame ${idx} ${d.j} inside ${W}x${H}`);
          assert.ok(d.inside, `frame ${idx} ${d.j} inside the video box on screen`);
          assert.equal(d.filled, C[d.j + '_tier'][idx] >= 1 && C[d.j + '_tier'][idx] <= 3, `frame ${idx} ${d.j}: filled marking follows the tier`);
        }
        assert.ok((await page.locator('[data-testid=overlay] line.v-limb').evaluateAll((a) => a.filter((e) => e.style.display !== 'none').length)) > 0);
        drawnTotal += drawn.length;
      }
      assert.ok(drawnTotal > 100, `skeleton elements were drawn (${drawnTotal} joints over ${picks.length} frames)`);

      // chart: one point per frame that has a value; frames without a speed leave a gap (not zero)
      const speed = C.pelvis_speed_torso_per_s;
      const d = await page.locator('[data-testid=chart] path[data-series]').first().getAttribute('d');
      const points = (d.match(/[ML]/g) || []).length, nulls = speed.filter((v) => v === null).length;
      assert.equal(speed.length, N);
      assert.equal(points + nulls, N, `chart: ${points} points + ${nulls} frames without a speed = ${N} frames`);
      assert.ok(points > N / 2);

      // CSV download equals frames.csv
      await page.locator('[data-tab=export]').click();   // the export buttons live in the Export tab (overnight phase 1)
      const [dl] = await Promise.all([page.waitForEvent('download'), page.locator('[data-testid=export-csv]').click()]);
      saved = path.join(WORK, `dl_${id}.csv`); await dl.saveAs(saved);
      // CONTRACT.md (GET /clips/{id}/export/csv): the `plateau` column is exported as `hips_still_spans`; every row is
      // byte-identical to frames.csv, which keeps the pipeline name `plateau`. So: header equal after that one rename, rows equal byte for byte.
      const exported = fs.readFileSync(saved), framesCsv = fs.readFileSync(path.join(clipDir, 'frames.csv'));
      const cut = (b) => { const i = b.indexOf(0x0a); assert.ok(i > 0, 'CSV has a header line'); return [b.subarray(0, i).toString('utf8'), b.subarray(i)]; };
      const [gotHead, gotRows] = cut(exported), [diskHead, diskRows] = cut(framesCsv);
      assert.equal(diskHead.split(',').filter((c) => c === 'plateau').length, 1, 'frames.csv on disk has one `plateau` column');
      assert.equal(gotHead, diskHead.split(',').map((c) => (c === 'plateau' ? 'hips_still_spans' : c)).join(','), 'export header = frames.csv header with plateau renamed to hips_still_spans');
      assert.ok(Buffer.compare(gotRows, diskRows) === 0, 'every exported row equals frames.csv byte for byte');

      // checks: rows and banners match checks.json
      const checks = JSON.parse(fs.readFileSync(path.join(clipDir, 'checks.json'), 'utf8'));
      assert.deepEqual(await page.locator('[data-check]').evaluateAll((a) => a.map((x) => [x.dataset.check, x.dataset.result])), checks.map((c) => [c.id, c.result]));
      const warns = checks.filter((c) => c.result === 'warn');
      const banners = await page.locator('.ca-banner--warn').evaluateAll((a) => a.map((x) => x.textContent));   // textContent: CSS upper-cases the label
      for (const c of warns) assert.ok(banners.some((b) => b.includes(c.label) && b.includes(c.detail)), `warning banner for ${c.id}`);
      assert.equal(banners.length, warns.length, 'no warning banner without a warn check');
      for (const c of checks) assert.ok((await page.locator(`[data-check=${c.id}]`).textContent()).includes(c.detail), `${c.id}: detail shown`);
      // measures: the ids and tags in the page are measures.json's
      const ms = JSON.parse(fs.readFileSync(path.join(clipDir, 'measures.json'), 'utf8')).measures;
      // 0.3.0: a measure with shown_with in the catalogue has no row of its own; it is named in its partner's data-also
      // CONTRACT.md (GET /catalogue): a measure in a group with "hidden": true stays in measures.json but is not shown on the review.
      // The hidden list is read from the app's catalogue, not typed here.
      const hidden = new Set(((await J('/catalogue')).body.groups || []).filter((g) => g.hidden).flatMap((g) => g.measures));
      const shownIds = ms.map((m) => m.id).filter((m) => !hidden.has(m));
      const rows = await page.locator('aside [data-measure]').evaluateAll((a) => a.map((x) => [x.dataset.measure, (x.dataset.also || '').split(' ').filter(Boolean)]));
      assert.deepEqual(rows.flatMap(([m, also]) => [m, ...also]).sort(), shownIds.slice().sort(), 'every measure not in a hidden group is on the page once, in a row or as a shared row');
      assert.deepEqual(rows.map((r) => r[0]), shownIds.filter((m) => !rows.some((r) => r[1].includes(m))), 'rows in measures.json order');
      assert.deepEqual(rows.flatMap(([m, also]) => [m, ...also]).filter((m) => hidden.has(m)), [], 'no measure of a hidden group is on the review');
      await shot('review');

      // ---- Delete: asks first, then removes every file
      const before = walk(clipDir);
      assert.ok(before.length >= 8, `files before delete: ${before.map((f) => path.basename(f)).join(', ')}`);
      await page.locator('[data-tab=about]').click();
      await page.locator('[data-testid=delete-clip]').click();
      await page.locator('[data-testid=confirm-no]').click();
      assert.ok(fs.existsSync(path.join(clipDir, 'clip.json')), 'cancelling the dialog deletes nothing');
      await page.locator('[data-testid=delete-clip]').click();
      await page.locator('[data-testid=confirm-yes]').click();
      await page.waitForURL(/#\/clips$/);
      await page.waitForFunction(() => !document.querySelector('[data-clip]'));
      assert.equal(fs.existsSync(clipDir), false, 'the clip folder is gone');
      assert.deepEqual(before.filter((f) => fs.existsSync(f)), [], 'every file is gone');
      assert.equal((await J(`/clips/${id}`)).status, 404);
      assert.deepEqual((await J('/clips')).body, []);

      assert.deepEqual(errors, []);
    } finally {
      // A failed run removes its own clip, so it cannot break the runs after it (they expect an empty clip list).
      if (saved) fs.rmSync(saved, { force: true });
      if (id && fs.existsSync(clipDir)) {
        for (let i = 0; i < 60; i++) {
          const r = await fetch(`${BASE}/api/clips/${id}`, { method: 'DELETE' }).catch(() => null);
          if (!r || r.status === 204 || r.status === 404) break;
          if (r.status === 409) await fetch(`${BASE}/api/clips/${id}/cancel`, { method: 'POST' }).catch(() => null);   // still processing: cancel, then delete
          await new Promise((res) => setTimeout(res, 1000));
        }
      }
      await ctx.close();
    }
  });
});

// job 9 (D-100): after every run above, nothing in the server, the pose script or the helpers tried to reach the network
test('offline: no network attempt by the server or the pipeline', () => {
  const lines = fs.existsSync(GUARD_LOG) ? fs.readFileSync(GUARD_LOG, 'utf8').split('\n').filter(Boolean) : [];
  assert.deepEqual(lines, [], lines.join('\n'));
});
