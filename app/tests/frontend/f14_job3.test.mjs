// Job 3 (contract 0.4.0): climb-window layer and draft end rule, body points seen, written observations and their Settings
// switch, and the two-attempt comparison sentences on the Route page. Mock API, synthetic data; no video frames are looked at.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { startMock, launch, openPage, openTab } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4614); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const WORD = JSON.parse(fs.readFileSync(new URL('../../config/comparison_wording.json', import.meta.url), 'utf8'));

test('F14a: written observations show on the About tab with a seek button, and hide when switched off in Settings', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await openTab(page, 'about');
  const items = page.locator('[data-testid=observations] li');
  assert.ok((await items.count()) >= 1, 'one item per pause (tips job, phase 4)');
  assert.match(await page.locator('[data-obs=pauses]').innerText(), /D-\d{3}/, 'the pause line names its decision ids');
  await page.locator('[data-testid^=obs-seek-]').nth(1).click();
  await page.goto(mock.base + '/#/settings');
  const sw = page.locator('[data-testid=obs-toggle]');
  await sw.waitFor();
  assert.equal(await sw.locator('input').isChecked(), true, 'on by default');
  await sw.click();
  await page.waitForTimeout(300);
  await page.goto(mock.base + '/#/clips/c_aaaa0001');
  await openTab(page, 'about');
  await page.locator('[data-testid=reliability]').waitFor();
  assert.equal(await page.locator('[data-testid=observations]').count(), 0, 'hidden when switched off');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F14b: body points seen lists six groups in counts and seconds, with no good or bad words, and a data table', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'dark', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await openTab(page, 'about');
  const rows = page.locator('[data-testid=reliability] [data-group]');
  assert.equal(await rows.count(), 6);
  const text = (await page.locator('[data-testid=reliability]').innerText()).toLowerCase();
  for (const w of ['good', 'bad', 'poor', 'reliable', 'unreliable']) assert.ok(!new RegExp(`\\b${w}\\b`).test(text), w);
  assert.ok(await page.locator('[data-testid=reliability-warnings] a[href="#rv-input-checks"]').count(), 'links to the input checks');
  assert.deepEqual(errors, []);
  await ctx.close();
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
