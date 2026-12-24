// Collect the user-facing text of every screen (overnight phase 8), against the mock, for the readability count.
// Opens each screen, its tabs, dialogs and closed sections, and writes {screen: [sentences or lines]} as JSON.
import fs from 'node:fs';
import { startMock, launch, openPage, openTab } from '../lib.mjs';
const mock = await startMock(4634); const browser = await launch(); const out = {};
const grab = (page) => page.evaluate(() => { document.querySelectorAll('details').forEach((d) => { d.open = true; }); return document.querySelector('main')?.innerText || document.body.innerText; });
try {
  const go = async (name, hash, ready, scenario = 'seeded', fn) => {
    await mock.reset(scenario);
    const { page, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash, allow: ['status of 4'], guideSeen: name !== 'first-run' });
    await page.locator(ready).first().waitFor({ timeout: 15000 }); await page.waitForTimeout(300);
    let t = await grab(page);
    if (fn) t += '\n' + (await fn(page));
    out[name] = t; await ctx.close();
  };
  await go('first-run', '#/upload', '[data-testid=guide-dialog]', 'nosex', async (p) => p.locator('body').innerText());
  await go('clips', '#/clips', '.ca-clip');
  await go('clips-empty', '#/clips', '[data-testid=empty]', 'empty');
  await go('upload', '#/upload', '[data-testid=dropzone]');
  await go('processing', '#/clips/c_aaaa0005', '[data-testid=stages]', 'seeded', async (p) => { await p.getByRole('button', { name: /cancel/i }).first().click(); return p.locator('.ca-modal').innerText(); });
  await go('failed', '#/clips/c_aaaa0004', '.ca-banner--error');
  await go('review', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', async (p) => { let t = ''; for (const k of ['layers', 'about', 'export']) { await openTab(p, k); t += '\n' + (await grab(p)); } return t; });
  await go('review-warnings', '#/clips/c_aaaa0002', '.ca-banner--warn');
  await go('route-check-off', '#/clips/c_aaaa0002/route', '[data-testid=empty]');
  await go('route-check-on', '#/clips/c_aaaa0001/route', '[data-testid=hold-map] polygon', 'holds');
  await go('routes', '#/routes', '[data-testid=route-list]');
  await go('route', '#/routes/r_00000001', '[data-testid=attempts]');
  await go('method', '#/method', '.ca-index', 'seeded', async (p) => { let t = ''; for (const s of ['measures', 'tags', 'limits']) { await p.locator(`[data-section=${s}]`).click(); await p.waitForTimeout(200); t += '\n' + (await grab(p)); } return t; });
  await go('settings', '#/settings', '.ca-seg', 'seeded', async (p) => { const b = p.getByRole('button', { name: /delete everything/i }).first(); if (await b.count()) { await b.click(); return p.locator('.ca-modal').innerText(); } return ''; });
} finally { await browser.close(); mock.stop(); }
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
console.log(Object.keys(out).map((k) => `${k}:${out[k].length}`).join(' '));
