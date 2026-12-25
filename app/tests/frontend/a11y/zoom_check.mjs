// 200% zoom check (overnight phase 7, WCAG 1.4.4, reference 1 in app/REFERENCES_VERIFIED.md; 1.4.10 is not in that file's list of checked criteria): a 1280 x 900 window at 200% zoom lays out as 640 x 450 CSS px,
// and 400% as 320 x 225. Each screen is opened at those sizes (device scale 2 and 4) and checked for sideways scrolling and
// for text cut off by its box. Not a test: prints one line per screen.
import { startMock, launch, openPage, noHorizontalOverflow, shot } from '../lib.mjs';
const SCREENS = [['clips', '#/clips', '.ca-clip'], ['upload', '#/upload', '[data-testid=dropzone]'], ['processing', '#/clips/c_aaaa0005', '[data-testid=stages]'],
  ['review', '#/clips/c_aaaa0001', '[data-testid=chart]'], ['route-check', '#/clips/c_aaaa0001/route', '[data-testid=hold-map] polygon', 'holds'], ['routes', '#/routes', '[data-testid=route-list]'],
  ['route', '#/routes/r_00000001', '[data-testid=attempts]'], ['method', '#/method', '.ca-index'], ['settings', '#/settings', '.ca-seg']];
const mock = await startMock(4633); const browser = await launch();
try {
  for (const [zoom, w, hgt] of [[200, 640, 450], [400, 320, 225]]) {
    for (const [name, hash, ready, scenario = 'seeded'] of SCREENS) {
      await mock.reset(scenario);
      const { page, ctx } = await openPage(browser, { width: w, height: hgt, base: mock.base, hash, allow: ['status of 4'] });
      await page.locator(ready).first().waitFor({ timeout: 15000 });
      const ok = await noHorizontalOverflow(page);
      const clipped = await page.evaluate(() => [...document.querySelectorAll('button,.ca-tag,.ca-label,h1,h2,h3,td,th,label')].filter((e) => {
        const cs = getComputedStyle(e); return cs.overflow !== 'visible' && e.scrollWidth > e.clientWidth + 1 && cs.textOverflow !== 'ellipsis'; }).map((e) => (e.innerText || '').trim().slice(0, 30)));
      if (zoom === 200) await shot(page, `zoom200-${name}`);
      console.log(`${zoom}% ${name.padEnd(12)} sideways scroll: ${ok ? 'no' : 'YES'}  clipped text: ${clipped.join(' | ') || '-'}`);
      await ctx.close();
    }
  }
} finally { await browser.close(); mock.stop(); }
