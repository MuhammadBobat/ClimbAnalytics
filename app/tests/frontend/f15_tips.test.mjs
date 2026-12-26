// Tips job (contract 0.5.0): Things to try at the top of the review page, its drop-down and empty state, the Settings switch,
// and one pause count everywhere on the page (text, items, measure row and chart bands). Mock API, synthetic data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, openTab } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4615); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F15a: Things to try sits above the charts, shows at most 3 cards, the rest in a drop-down, each card traceable', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0002' });
  const sec = page.locator('[data-testid=tips]');
  await sec.waitFor();
  await page.locator('[data-testid=chart]').first().waitFor();
  const above = await page.evaluate(() => { const t = document.querySelector('[data-testid=tips]'), c = document.querySelector('[data-testid=chart]');
    return !!(t.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING); });
  assert.ok(above, 'the section comes before the charts');
  const main = sec.locator('[data-testid=tips-main] article');
  assert.equal(await main.count(), 3, 'three cards in the main list (four fired on this synthetic clip)');
  const more = sec.locator('[data-testid=tips-more]');
  assert.match(await more.locator('summary').innerText(), /\(1\)$/);
  assert.equal(await more.locator('article').isVisible(), false, 'the drop-down starts closed');
  await more.locator('summary').click();
  assert.equal(await more.locator('article').count(), 1);
  for (const a of await sec.locator('article').all()) {
    for (const f of ['saw', 'try', 'evidence', 'limits']) assert.ok((await a.locator(`[data-field=${f}]`).innerText()).trim().length > 0, `card has ${f}`);
    assert.ok(await a.locator('[data-status=exploratory]').count(), 'Exploratory tag');
    for (const k of ['data-rule', 'data-decisions', 'data-time']) assert.ok(await a.getAttribute(k), `card carries ${k}`);
  }
  const filming = sec.locator('article[data-about=filming]').first();
  assert.match(await filming.innerText(), /About filming, not climbing/i);   // the tag is shown in capitals by CSS
  // R1 (a common tip) ranks below the filming cards (mechanical argument)
  assert.equal(await more.locator('article').getAttribute('data-rule'), 'R1');
  await more.locator('article[data-rule=R1] button').click();
  const t = Number((await more.locator('article[data-rule=R1]').getAttribute('data-time')).split('-')[0]);
  await page.waitForFunction((x) => Math.abs(document.querySelector('video').currentTime - x) < 0.3, t, { timeout: 5000 });
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F15b: no card fired gives "Nothing stood out in this clip."', async () => {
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
  assert.match(await sw.innerText(), /Show Things to try and written observations/);
  await sw.click();
  await page.waitForTimeout(300);
  await page.goto(mock.base + '/#/clips/c_aaaa0001');
  await page.locator('[data-testid=chart]').first().waitFor();
  assert.equal(await page.locator('[data-testid=tips]').count(), 0, 'hidden when switched off');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F15d: one pause count on the page: the line, its numbered items, the measure row and the chart bands agree', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme: 'light', base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').first().waitFor();
  const bands = await page.locator('[data-testid=chart] rect[data-band]:not([data-band=""])').count();
  const labels = await page.locator('[data-testid=chart] [data-band-label]').evaluateAll((ns) => ns.map((x) => x.textContent));
  await openTab(page, 'about');
  const n = Number(await page.locator('[data-obs=pauses]').getAttribute('data-count'));
  const lead = await page.locator('[data-obs=pauses] p').first().innerText();
  const items = await page.locator('[data-obs=pauses] li').count();
  await openTab(page, 'measures');
  const row = await page.locator('[data-measure=plateau_count] [data-testid=value]').innerText();
  assert.ok(n >= 1);
  assert.equal(bands, n); assert.deepEqual(labels, Array.from({ length: n }, (_, k) => String(k + 1)));
  assert.equal(items, n); assert.match(lead, new RegExp(`^${n} pause`)); assert.match(row, new RegExp(`^${n}\\b`));
  assert.deepEqual(errors, []);
  await ctx.close();
});
