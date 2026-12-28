import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startMock, launch, openPage } from './lib.mjs';

// Job 9 (DECISIONS.md D-101): the filming guide of docs/FILMING_GUIDE.md is shown once on first use (Upload page dialog,
// without the session list) and in full on the Method page (with the session list as a checklist).
const here = path.dirname(fileURLToPath(import.meta.url));
const MD = fs.readFileSync(path.resolve(here, '../../../docs/FILMING_GUIDE.md'), 'utf8');
const TITLES = [...MD.matchAll(/^## (.+)$/gm)].map((m) => m[1].trim());
const TICKS = [...MD.matchAll(/^- \[ \] (.+)$/gm)].map((m) => m[1].trim());
let mock, browser;
test.before(async () => { mock = await startMock(4620); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F20: the filming guide shows once on first use, without the session list', async () => {
  await mock.reset('seeded');
  const { page, ctx, errors } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/upload', guideSeen: false });
  const body = page.locator('[data-testid=guide-dialog] [data-testid=guide-body]');
  await body.waitFor();
  const shown = await body.locator('[data-guide-section]').evaluateAll((s) => s.map((x) => x.getAttribute('data-guide-section')));
  assert.deepEqual(shown, TITLES.filter((t) => t !== 'Filming session list'));
  assert.match(await body.innerText(), /None of this has been tested as a rule/);
  assert.match(await body.innerText(), /on the Method page/);
  await page.locator('[data-testid=guide-ok]').click();
  await page.reload();
  await page.locator('[data-testid=dropzone]').waitFor();
  assert.equal(await page.locator('[data-testid=guide-dialog]').count(), 0, 'not shown a second time');
  await page.locator('[data-testid=guide-link]').click();
  await page.locator('[data-testid=filming-guide]').waitFor();
  assert.equal(new URL(page.url()).hash, '#/method');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F20: the Method page shows the whole guide, the session list as a checklist', async () => {
  await mock.reset('seeded');
  for (const width of [1280, 390]) {
    const { page, ctx, errors } = await openPage(browser, { width, height: 900, base: mock.base, hash: '#/method' });
    const g = page.locator('[data-testid=filming-guide]');
    await g.waitFor();
    assert.deepEqual(await g.locator('[data-guide-section]').evaluateAll((s) => s.map((x) => x.getAttribute('data-guide-section'))), TITLES);
    const list = g.locator('[data-guide-section="Filming session list"] [data-guide-kind=checklist] li');
    assert.equal(await list.count(), TICKS.length);
    assert.deepEqual((await list.allInnerTexts()).map((t) => t.replace('\u2610', '').trim()), TICKS);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), `no sideways scroll at ${width}`);
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});
