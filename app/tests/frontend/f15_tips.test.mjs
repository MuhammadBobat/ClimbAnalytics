// Tips job (contract 0.5.0) and follow-up (0.6.0): Things to try at the top of the review page, its empty state and the Settings
// switch; R1, R7 and R15 never show; no pause band, list, count or time anywhere on the review page (OD-41), and the Method page
// says the pause measure is being checked. Mock API, synthetic data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, openTab } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4615); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F15a: Things to try sits above the charts; its card is traceable and its Go-to button seeks the video', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0001' });
  const sec = page.locator('[data-testid=tips]');
  await sec.waitFor();
  await page.locator('[data-testid=chart]').first().waitFor();
  const above = await page.evaluate(() => { const t = document.querySelector('[data-testid=tips]'), c = document.querySelector('[data-testid=chart]');
    return !!(t.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING); });
  assert.ok(above, 'the section comes before the charts');
  const cards = sec.locator('article');
  assert.equal(await cards.count(), 1, 'only R6 can fire now; it fires on this synthetic clip (1.0 s, below the 1.143 s cut)');
  const a = cards.first();
  assert.equal(await a.getAttribute('data-rule'), 'R6');
  for (const f of ['saw', 'try', 'evidence', 'limits']) assert.ok((await a.locator(`[data-field=${f}]`).innerText()).trim().length > 0, `card has ${f}`);
  assert.ok(await a.locator('[data-status=exploratory]').count(), 'Exploratory tag');
  for (const k of ['data-rule', 'data-decisions', 'data-time']) assert.ok(await a.getAttribute(k), `card carries ${k}`);
  assert.equal(await sec.locator('[data-testid=tips-more]').count(), 0, 'nothing for the drop-down');
  assert.equal(await sec.locator('article[data-rule=R1], article[data-rule=R7], article[data-rule^=R15], article[data-about=filming]').count(), 0);
  await a.locator('button').click();
  const t = Number((await a.getAttribute('data-time')).split('-')[1]);
  await page.waitForFunction((x) => Math.abs(document.querySelector('video').currentTime - x) < 0.3, t, { timeout: 5000 });
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F15b: no card fired gives "Nothing stood out in this clip." (R6 silent when the camera warned: back-end test)', async () => {
  await mock.reset('notips');
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, theme: 'dark', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=tips-empty]').waitFor();
  assert.equal(await page.locator('[data-testid=tips-empty]').innerText(), 'Nothing stood out in this clip.');
  assert.equal(await page.locator('[data-testid=tips-more]').count(), 0);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F15c: the renamed Settings switch hides the whole section', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/settings' });
  const sw = page.locator('[data-testid=obs-toggle]');
  await sw.waitFor();
  assert.match(await sw.innerText(), /Show Things to try/);
  assert.ok(!/observations/i.test(await sw.innerText()));
  await sw.click();
  await page.waitForTimeout(300);
  await page.goto(mock.base + '/#/clips/c_aaaa0001');
  await page.locator('[data-testid=chart]').first().waitFor();
  assert.equal(await page.locator('[data-testid=tips]').count(), 0, 'hidden when switched off');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F15d: no pause band, list, count or time on the review page; the Method page says the pause measure is being checked', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').first().waitFor();
  assert.equal(await page.locator('[data-testid=chart] rect[data-band], [data-testid=chart] [data-band-label]').count(), 0, 'no band');
  assert.ok(!/pause/i.test(await page.locator('main').innerText()), 'no pause word on the visible page');
  for (const tab of ['measures', 'about']) {
    await openTab(page, tab);
    assert.equal(await page.locator('[data-measure^=plateau]').count(), 0, `${tab}: no pause measure row`);
    assert.ok(!/pause/i.test(await page.locator(`[data-pane=${tab}]`).innerText()), `${tab}: no pause text`);
  }
  await page.goto(mock.base + '/#/method');
  await page.locator('.ca-index').first().waitFor();
  await page.locator('[data-section=limits] [role=button]').first().click();
  assert.match(await page.locator('[data-testid=limits-pauses]').innerText(), /The pause measure is being checked/);
  await page.locator('[data-section=measures] [role=button]').first().click();
  assert.match(await page.locator('[data-group=pauses] [data-testid=group-hidden-note]').innerText(), /being checked/);
  assert.deepEqual(errors, []);
  await ctx.close();
});
