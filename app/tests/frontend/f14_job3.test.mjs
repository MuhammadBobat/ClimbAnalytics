// Job 3 (contract 0.4.0): climb-window layer and draft end rule, and the two-attempt comparison sentences on the Route page.
// Tips follow-up: body points seen and written observations are gone (F14a); long body-point gaps are warnings (F14b). Mock API, synthetic data; no video frames are looked at.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { startMock, launch, openPage, openTab } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4614); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const WORD = JSON.parse(fs.readFileSync(new URL('../../config/comparison_wording.json', import.meta.url), 'utf8'));

test('F14a: the About tab has no written observations and no Body points seen panel (tips follow-up, OD-39, OD-41)', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await openTab(page, 'about');
  await page.locator('#rv-input-checks').waitFor();
  for (const sel of ['[data-testid=observations]', '[data-obs]', '[data-testid=reliability]', '[data-testid=about-clip]']) assert.equal(await page.locator(sel).count(), 0, sel);
  const text = await page.locator('[data-pane=about]').innerText();
  assert.ok(!/Body points seen|Written observations|pause/i.test(text), 'no panel, no pause text');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F14b: a body point not seen for a long time in a row is a warning at the top, never a panel or a card', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'dark', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').first().waitFor();
  assert.equal(await page.locator('[data-body-warning]').count(), 0, 'no gap on this synthetic clip reaches the real cut');
  await ctx.close();
  await mock.reset('bodywarn');                  // mock only: a test cut of 0.5 s, so the synthetic gaps of 0.67 s warn
  const p2 = await openPage(browser, { width: 1280, height: 900, theme: 'dark', base: mock.base, hash: '#/clips/c_aaaa0001' });
  const w = p2.page.locator('[data-body-warning]');
  await w.first().waitFor();
  assert.ok((await w.count()) >= 1);
  assert.match(await w.first().innerText(), /not seen for a while/i);   // the label is shown in capitals by CSS
  assert.match(await w.first().innerText(), /in a row, from \d+\.\d s to \d+\.\d s/);
  const pos = await p2.page.evaluate(() => { const b = document.querySelector('[data-body-warning]'), c = document.querySelector('[data-testid=chart]');
    return !!(b.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING); });
  assert.ok(pos, 'the warning sits at the top, before the charts');
  assert.equal(await p2.page.locator('[data-testid=tips] [data-about=filming]').count(), 0, 'no filming card');
  assert.deepEqual([...errors, ...p2.errors], []);
  await p2.ctx.close();
});

test('F14c: Route compare shows the two fixed sentences, names attempts by clip and date, and never says better or worse', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/routes/r_00000001' });
  const always = page.locator('[data-testid=cmp-always]');
  await always.waitFor();
  assert.deepEqual((await always.locator('p').allInnerTexts()).map((s) => s.trim()), WORD.always, 'same text as the wording file');
  await page.locator('text=Compare two').click();
  await page.locator('[data-testid=cmp-sentences]').waitFor();
  const s = await page.locator('[data-testid=cmp-sentences]').innerText();
  assert.match(s, /IMG_\d+\.MOV \(\d{4}-\d{2}-\d{2}\)/, 'named by clip and date');
  assert.ok(!/\b(better|worse|improv\w*|should)\b/i.test(s));
  assert.equal(await page.locator('[data-testid=cmp-always]').count(), 1, 'still shown in compare mode');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F14d: climb window layer and draft end rule: None by default, whole clip stays the main value', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0001' });
  const ctl = page.locator('[data-testid=cw-control]');
  await ctl.waitFor();
  assert.ok(await page.locator('[data-testid=chart-markers]').count(), 'markers drawn (hidden until switched on)');
  assert.equal(await page.locator('[data-testid=chart-markers]').first().isVisible(), false, 'hidden by default');
  assert.deepEqual(errors, []);
  await ctx.close();
});
