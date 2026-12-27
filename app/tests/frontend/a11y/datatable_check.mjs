// "Data table" button check (second overnight run, phase 3). Not a test: prints one line per button and screen.
// For each chart's Data table button on the review and route screens, light and dark, keyboard only: Tab until it has
// focus, then record its accessible name, the focus ring, its size (WCAG 2.5.8: 24 x 24 CSS px), its text contrast against
// the panel behind it (1.4.3: 4.5:1), that it is never display:none, and that Enter opens the table below the chart
// and Space closes it again (aria-expanded follows). Usage: node a11y/datatable_check.mjs
import { startMock, launch, openPage } from '../lib.mjs';

const SCREENS = [['review', '#/clips/c_aaaa0001'], ['route-compare', '#/routes/r_00000001', 'compare']];
const mock = await startMock(4634);
const browser = await launch();
let bad = 0;
try {
  for (const theme of ['light', 'dark']) {
    for (const [name, hash, mode] of SCREENS) {
      await mock.reset('seeded');
      const { page, ctx, errors } = await openPage(browser, { width: 1280, height: 900, theme, base: mock.base, hash, allow: ['status of 4'] });
      if (mode === 'compare') { await page.locator('.ca-seg button', { hasText: 'Compare two' }).click(); await page.locator('[data-testid=compare]').waitFor(); }
      await page.locator('[data-testid=chart-table-btn]').first().waitFor();
      const n = await page.locator('[data-testid=chart-table-btn]').count();
      await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
      for (let k = 0; k < n; k++) {
        // keyboard only: Tab until this button has focus
        let reached = false;
        for (let i = 0; i < 200 && !reached; i++) {
          await page.keyboard.press('Tab');
          reached = await page.evaluate((k) => document.activeElement === document.querySelectorAll('[data-testid=chart-table-btn]')[k], k);
        }
        const facts = await page.evaluate((k) => {
          const b = document.querySelectorAll('[data-testid=chart-table-btn]')[k];
          const cs = getComputedStyle(b); const r = b.getBoundingClientRect();
          const rgb = (s) => (s.match(/[\d.]+/g) || []).map(Number);
          const lum = ([R, G, B]) => [R, G, B].map((c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }).reduce((a, c, i) => a + c * [0.2126, 0.7152, 0.0722][i], 0);
          let el = b, bg = null;
          while (el && !bg) { const c = getComputedStyle(el).backgroundColor; const v = rgb(c); if (v.length && (v.length < 4 || v[3] > 0)) bg = v; el = el.parentElement; }
          const fg = rgb(cs.color); const [a, c] = [lum(fg), lum(bg || [255, 255, 255])].sort((x, y) => y - x);
          return { name: b.getAttribute('aria-label') || b.innerText, tag: b.tagName.toLowerCase(), display: cs.display, ring: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 1,
            w: Math.round(r.width), h: Math.round(r.height), contrast: Math.round(((a + 0.05) / (c + 0.05)) * 100) / 100, font: cs.fontSize, expanded: b.getAttribute('aria-expanded') };
        }, k);
        await page.keyboard.press('Enter');
        const opened = await page.evaluate((k) => { const b = document.querySelectorAll('[data-testid=chart-table-btn]')[k]; const t = document.getElementById(b.getAttribute('aria-controls'));
          return { expanded: b.getAttribute('aria-expanded'), shown: !t.hidden && t.getBoundingClientRect().height > 0, rows: t.querySelectorAll('tbody tr').length, below: t.getBoundingClientRect().top >= b.getBoundingClientRect().bottom - 1, btnDisplay: getComputedStyle(b).display }; }, k);
        await page.keyboard.press('Space');
        const closed = await page.evaluate((k) => { const b = document.querySelectorAll('[data-testid=chart-table-btn]')[k]; const t = document.getElementById(b.getAttribute('aria-controls'));
          return { expanded: b.getAttribute('aria-expanded'), hidden: t.hidden, btnDisplay: getComputedStyle(b).display, focusStays: document.activeElement === b }; }, k);
        const ok = reached && facts.tag === 'button' && facts.ring && facts.w >= 24 && facts.h >= 24 && facts.contrast >= 4.5 && facts.display !== 'none'
          && opened.expanded === 'true' && opened.shown && opened.rows > 0 && opened.below && closed.expanded === 'false' && closed.hidden && closed.btnDisplay !== 'none' && closed.focusStays;
        if (!ok) bad++;
        console.log(`${theme.padEnd(5)} ${name.padEnd(14)} #${k + 1} ${ok ? 'ok  ' : 'FAIL'} name="${facts.name}" reached by Tab: ${reached}, ring: ${facts.ring}, ${facts.w}x${facts.h} px, text ${facts.font}, contrast ${facts.contrast}:1, display ${facts.display}; Enter: expanded ${opened.expanded}, table shown ${opened.shown} below the button ${opened.below} (${opened.rows} rows); Space: expanded ${closed.expanded}, table hidden ${closed.hidden}, button display ${closed.btnDisplay}, focus kept ${closed.focusStays}`);
      }
      if (errors.length) { bad++; console.log('console errors:', errors.join(' | ')); }
      await ctx.close();
    }
  }
} finally { await browser.close(); mock.stop(); }
console.log(bad ? `${bad} problem(s)` : 'all Data table buttons pass');
process.exit(bad ? 1 : 0);
