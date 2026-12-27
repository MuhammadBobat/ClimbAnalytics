import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage } from './lib.mjs';

// Phase 6 (second overnight run) error audit: the upload page printed the word "null" under its heading whenever sex
// was already set (native replaceChildren writes a null argument as text). This pins that no screen shows program
// values such as null, undefined, NaN or [object Object] as text.
let mock, browser;
test.before(async () => { mock = await startMock(4613); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const SCREENS = [['#/clips', '.ca-clip'], ['#/upload', '[data-testid=dropzone]'], ['#/clips/c_aaaa0005', '[data-testid=stages]'],
  ['#/clips/c_aaaa0004', '.ca-banner--error'], ['#/clips/c_aaaa0001', '[data-testid=chart]'], ['#/clips/c_aaaa0002', '.ca-banner--warn'],
  ['#/routes', '[data-testid=route-list]'], ['#/routes/r_00000001', '[data-testid=attempts]'], ['#/method', '.ca-index'],
  ['#/settings', '.ca-seg'], ['#/clips/c_00000000', 'h1'], ['#/nowhere', 'h1']];
const STRAY = /\bnull\b|\bundefined\b|\bNaN\b|\[object /;

test('F13: no screen shows null, undefined, NaN or [object ...] as text', async () => {
  for (const [hash, ready] of SCREENS) {
    await mock.reset('seeded');
    const { page, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash, allow: ['status of 4'] });
    await page.locator(ready).first().waitFor();
    for (const tab of hash === '#/clips/c_aaaa0001' ? ['measures', 'layers', 'about', 'export'] : [null]) {
      if (tab) { await page.locator(`[data-tab=${tab}]`).click(); await page.locator(`[data-pane=${tab}]`).waitFor({ state: 'visible' }); }
      const text = await page.locator('body').innerText();
      const m = text.match(STRAY);
      assert.equal(m, null, `${hash}${tab ? ' ' + tab : ''}: stray "${m && m[0]}" in "${m && text.slice(Math.max(0, m.index - 60), m.index + 20).replace(/\s+/g, ' ')}"`);
    }
    await ctx.close();
  }
});
