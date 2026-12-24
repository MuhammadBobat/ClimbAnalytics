import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4604); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F4: running clip shows stages from clip.json, progress, leave note; cancel says a running clip cannot be cancelled yet', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0005' });
  await page.locator('[data-testid=stages]').waitFor();
  assert.deepEqual(await page.locator('[data-stage]').evaluateAll((a) => a.map((x) => x.dataset.stage)), ['uploaded', 'checks', 'pose', 'measures', 'holds_route']);
  assert.equal(await page.locator('[data-stage=holds_route]').getAttribute('data-status'), 'skipped');
  assert.match(await page.locator('[data-stage=holds_route]').innerText(), /Not available/i);
  assert.match(await page.locator('.ca-panel__head').first().innerText(), /\d+%/);
  assert.match(await page.locator('.ca-banner--info').innerText(), /Processing continues in the background/);
  assert.equal(await page.locator('[data-testid=state-tag]').innerText(), 'RUNNING');
  // a running clip cannot be cancelled yet: the button says so and nothing is deleted
  await page.locator('[data-testid=cancel-delete]').click();
  await page.locator('[data-testid=cannot-cancel]').waitFor();
  await page.locator('[data-testid=guide-ok]').click();
  assert.equal((await (await fetch(mock.base + '/api/clips/c_aaaa0005')).status), 200);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F4: failed clip shows reason, retry runs it again; phone layout does not overflow', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/clips/c_aaaa0004' });
  await page.locator('.ca-banner--error').waitFor();
  assert.match(await page.locator('.ca-banner--error').innerText(), /The file could not be read\./);
  assert.ok(await noHorizontalOverflow(page));
  await page.locator('[data-testid=retry]').click();
  await page.locator('[data-testid=state-tag]', { hasText: /queued|running/i }).waitFor();
  // the mock finishes a retried job in about 8 s; the page then moves on to the review
  await page.waitForFunction(() => !document.querySelector('[data-testid=stages]'), null, { timeout: 20000 });
  assert.deepEqual(errors, []);
  await ctx.close();
});
