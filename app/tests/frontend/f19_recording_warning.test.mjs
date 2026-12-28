import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage } from './lib.mjs';

// Job 9 (DECISIONS.md D-101, contract 0.10.0): the Route page table and the two-attempt view warn when attempts differ in
// frame rate or picture size, in the same style as the different-bases warning (a 'Compare with care' warning banner).
// Mock scenarios: seeded (all the same), rec_fps, rec_size, rec_both (attempt c_aaaa0002 changed).
let mock, browser;
test.before(async () => { mock = await startMock(4619); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const KEY = "'similar' must not be read as 'the same'";
const CASES = [['seeded', null], ['rec_fps', 'different frame rates ('], ['rec_size', 'different picture sizes ('], ['rec_both', 'different frame rates and picture sizes (']];

for (const [scenario, what] of CASES) {
  test(`F19: ${scenario}: the frame-rate and picture-size warning on the Route page and in the compare view`, async () => {
    await mock.reset(scenario);
    const { page, ctx, errors } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/routes/r_00000001' });
    await page.locator('[data-testid=attempts]').waitFor();
    const top = page.locator('[data-testid=recording-warning]');
    if (!what) assert.equal(await top.count(), 0, 'no warning when every attempt has the same settings');
    else {
      assert.equal(await top.count(), 1);
      const b = top.locator('.ca-banner--warn');
      assert.equal(await b.count(), 1, 'a warning banner, the style of the different-bases warning');
      const t = await b.innerText();
      assert.match(t, /Compare with care/); assert.ok(t.includes(what), t); assert.ok(t.includes(KEY), t);
    }
    await page.locator('text=Compare two').first().click();
    await page.locator('[data-testid=compare]').waitFor();
    assert.equal(await page.locator('[data-testid=recording-warning]').count(), 0, 'the compare view uses its own warnings for the two chosen');
    const ids = await page.$$eval('select[data-testid=cmp-0], select[data-testid=cmp-1]', (o) => o.map((x) => x.value));
    assert.deepEqual(ids.sort(), ['c_aaaa0001', 'c_aaaa0002']);
    const warns = page.locator('[data-testid=cmp-warnings] .ca-banner--warn', { hasText: KEY });
    assert.equal(await warns.count(), what ? 1 : 0);
    if (what) { const t = await warns.innerText(); assert.ok(t.includes(what), t); assert.match(t, /Compare with care/); }
    assert.deepEqual(errors, []);
    await ctx.close();
  });
}
