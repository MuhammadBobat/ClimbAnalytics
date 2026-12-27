// J3: what the front end assumes about GET /frames, checked against the shape the REAL server writes (found on a 12 s own clip,
// see app/BACKEND_NOTES.md): missing values are JSON null (never NaN), tier 0 observed, 2 filled, 3 stale (no position),
// 4 unavailable (no position), face points have an empty tier where they have no position.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4610); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const seek = async (page, frame) => {
  await page.locator('video').evaluate((v, t) => { v.pause(); v.currentTime = t; }, (frame + 0.5) / 30);
  await page.waitForTimeout(250);
};
const visibleJoints = (page) => page.locator('[data-joint]').evaluateAll((a) => a.filter((e) => e.style.display !== 'none').map((e) => e.dataset.joint));

test('J3: /frames carries missing values as null, never NaN, and tiers without positions', async () => {
  await mock.reset('seeded');
  const raw = await (await fetch(mock.base + '/api/clips/c_aaaa0001/frames')).text();
  assert.ok(!/NaN|Infinity/.test(raw));
  const c = JSON.parse(raw).columns;
  assert.equal(c.nose_x[70], null); assert.equal(c.nose_tier[70], null);          // face point with no position: empty tier
  assert.equal(c.left_ankle_x[260], null); assert.equal(c.left_ankle_tier[260], 4); // unavailable
  assert.equal(c.left_knee_x[305], null); assert.equal(c.left_knee_tier[305], 3);   // stale
  assert.equal(c.left_wrist_tier[130], 2); assert.notEqual(c.left_wrist_x[130], null);
});

test('J3: only joints that have a position are drawn; filled ones are marked', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  await seek(page, 40);
  assert.equal((await visibleJoints(page)).length, 17, 'all 17 joints at a normal frame');
  await seek(page, 70);
  const face = await visibleJoints(page);
  assert.ok(!face.includes('nose') && !face.includes('left_ear') && face.length === 12, `face points hidden: ${face}`);
  await seek(page, 260);
  const a = await visibleJoints(page);
  assert.ok(!a.includes('left_ankle') && !a.includes('right_ankle') && a.length === 15, `tier 4: ${a}`);
  await seek(page, 305);
  assert.ok(!(await visibleJoints(page)).includes('left_knee'), 'tier 3 has no position, nothing drawn');
  await seek(page, 130);
  assert.equal(await page.locator('[data-joint=left_wrist]').evaluate((e) => e.classList.contains('v-joint--filled') && e.style.display !== 'none'), true);
  assert.equal(await page.locator('[data-joint=left_hip]').evaluate((e) => e.classList.contains('v-joint--filled')), false);
  await seek(page, 206);
  assert.deepEqual(await visibleJoints(page), [], 'no climber found: no skeleton');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('J3: a position with an empty tier (a face point) is observed, not filled', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips' });
  const r = await page.evaluate(async () => {
    const { prepare } = await import('/js/frames.js');
    const F = prepare({ fps: 30, n_frames: 3, columns: { t_s: [0, 1 / 30, 2 / 30], nose_x: [1, null, 3], nose_y: [1, null, 3], nose_tier: [null, null, '0'], left_wrist_x: [1, 2, 3], left_wrist_y: [1, 2, 3], left_wrist_tier: [0, 2, 4] } });
    return [F.joint(0, 'nose'), F.joint(1, 'nose'), F.joint(2, 'nose'), F.joint(1, 'left_wrist'), F.joint(2, 'left_wrist'), F.joint(0, 'right_knee')];
  });
  assert.deepEqual(r.map((x) => x && x.filled), [false, undefined, false, true, false, undefined].map((x, i) => (i === 1 || i === 5 ? null : x)));
  assert.deepEqual(errors, []);
  await ctx.close();
});
