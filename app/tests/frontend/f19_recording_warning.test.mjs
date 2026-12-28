import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage } from './lib.mjs';

// Job 9 (D-101) and finish-1228-merge (DECISIONS.md D-102, contract 0.11.0): the Route page table and the two-attempt view
// each show ONE 'Compare with care' warning (the style of the different-bases warning, D-098) that lists every cause.
// Mock scenarios (attempt c_aaaa0002 changed): seeded = only its camera check differs; rec_none = nothing differs;
// rec_fps = only frame rate; rec_size = only picture size; rec_both = picture size and frame rate.
let mock, browser;
test.before(async () => { mock = await startMock(4619); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const END = 'Camera position was not checked. Compare with care.';
const KEY = "'similar' must not be read as 'the same'";
// scenario, causes in the table view (every attempt), causes in the compare view (attempts 1 and 2)
const CASES = [
  ['rec_none', [], []],
  ['seeded', [], ['camera_motion']],
  ['rec_fps', ['frame_rate'], ['frame_rate']],
  ['rec_size', ['picture_size'], ['picture_size']],
  ['rec_both', ['picture_size', 'frame_rate'], ['picture_size', 'frame_rate']],
];

// the test that fails if two separate warnings show for one comparison: one warn banner on the page, one 'Compare with care'
async function oneWarning(page, causes) {
  const banners = page.locator('.ca-banner--warn');
  assert.equal(await banners.count(), 1, 'one warning banner for one comparison');
  const t = await banners.innerText();
  assert.equal(t.toLowerCase().split('compare with care').length - 1, 2, `title once and the closing sentence once: ${t}`);
  const box = page.locator('[data-testid=compare-caution]');
  assert.equal(await box.count(), 1);
  assert.equal(await box.getAttribute('data-causes'), causes.join(' '));
  const lines = await box.locator('li[data-line]').evaluateAll((li) => li.map((x) => x.dataset.line));
  if (!causes.length) { assert.deepEqual(lines, []); assert.ok(t.includes(END), t); assert.ok(!t.includes(KEY), t); return t; }
  const rec = causes.some((c) => c === 'frame_rate' || c === 'picture_size');
  assert.deepEqual(lines, [...causes, ...(rec ? ['speed_check'] : []), 'end']);
  assert.equal(t.includes(KEY), rec, t);
  if (causes.includes('picture_size')) assert.match(t, /picture size differs.*camera was in a different place/s, 'the camera-position cause is kept');
  if (causes.includes('frame_rate')) assert.match(t, /frame rate differs/);
  if (causes.includes('camera_motion')) assert.match(t, /camera-motion check differs/);
  return t;
}

for (const [scenario, table, compare] of CASES) {
  test(`F19: ${scenario}: one 'Compare with care' warning in the table view and in the compare view`, async () => {
    await mock.reset(scenario);
    const { page, ctx, errors } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/routes/r_00000001' });
    await page.locator('[data-testid=attempts]').waitFor();
    await oneWarning(page, table);
    await page.locator('text=Compare two').first().click();
    await page.locator('[data-testid=compare]').waitFor();
    const ids = await page.$$eval('select[data-testid=cmp-0], select[data-testid=cmp-1]', (o) => o.map((x) => x.value));
    assert.deepEqual(ids.sort(), ['c_aaaa0001', 'c_aaaa0002']);
    await oneWarning(page, compare);
    assert.deepEqual(errors, []);
    await ctx.close();
  });
}
