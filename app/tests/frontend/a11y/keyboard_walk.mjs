// Keyboard walk (overnight phase 7). Not a test: for each screen, presses Tab until focus comes back round, and records
// each stop (name, role), whether a focus indicator is drawn (outline or box-shadow), and the target size. Also lists
// clickable elements that Tab never reaches, and pointer targets under 24 x 24 CSS px (WCAG 2.2, 2.5.8).
// Usage: node a11y/keyboard_walk.mjs [out.json]
import fs from 'node:fs';
import { startMock, launch, openPage, openTab } from '../lib.mjs';

const SCREENS = [
  ['clips', '#/clips', '.ca-clip'], ['upload', '#/upload', '[data-testid=dropzone]'], ['processing', '#/clips/c_aaaa0005', '[data-testid=stages]'],
  ['failed', '#/clips/c_aaaa0004', '.ca-banner--error'], ['review', '#/clips/c_aaaa0001', '[data-testid=chart]'],
  ['review-layers', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'layers'], ['review-export', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'export'],
  ['review-about', '#/clips/c_aaaa0001', '[data-testid=chart]', 'seeded', 'about'],
  ['route-check-on', '#/clips/c_aaaa0001/route', '[data-testid=hold-map] polygon', 'holds'], ['routes', '#/routes', '[data-testid=route-list]'],
  ['route', '#/routes/r_00000001', '[data-testid=attempts]'], ['method', '#/method', '.ca-index'], ['settings', '#/settings', '.ca-seg'],
];
const mock = await startMock(4632);
const browser = await launch();
const out = [];
try {
  for (const [name, hash, ready, scenario = 'seeded', tab] of SCREENS) {
    await mock.reset(scenario);
    const { page, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash, allow: ['status of 4'] });
    await page.locator(ready).first().waitFor({ timeout: 15000 });
    if (tab) { await openTab(page, tab); }
    await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
    const stops = [];
    for (let i = 0; i < 120; i++) {
      await page.keyboard.press('Tab');
      const s = await page.evaluate(() => {
        const e = document.activeElement; if (!e || e === document.body) return null;
        if (!e.dataset.kw) e.dataset.kw = String(Math.random()).slice(2, 10);
        const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
        // a switch draws its ring on the next sibling (input:focus-visible + i)
        const sib = e.nextElementSibling ? getComputedStyle(e.nextElementSibling) : null;
        const ring = (c) => c && ((c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) >= 1) || (c.boxShadow && c.boxShadow !== 'none') || (e.tagName === 'polygon' && parseFloat(c.strokeWidth) >= 3));
        const name = (e.getAttribute('aria-label') || e.innerText || e.getAttribute('title') || e.value || '').trim().replace(/\s+/g, ' ').slice(0, 50);
        return { kw: e.dataset.kw, tag: e.tagName.toLowerCase(), role: e.getAttribute('role') || '', name, ring: !!(ring(cs) || ring(sib)), w: Math.round(r.width), h: Math.round(r.height) };
      });
      if (!s) continue;
      if (stops.length && stops.some((x) => x.kw === s.kw)) break;   // back round to a stop seen before
      stops.push(s);
    }
    const unreachable = await page.evaluate(() => [...document.querySelectorAll('button,a[href],input,select,textarea,[role=button],[tabindex]')]
      .filter((e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && !e.disabled && !e.dataset.kw && e.tabIndex >= 0; })
      .map((e) => `${e.tagName.toLowerCase()} ${(e.getAttribute('aria-label') || e.innerText || '').trim().slice(0, 40)}`));
    const small = await page.evaluate(() => [...document.querySelectorAll('button,a[href],input:not(.sr),select,[role=button],label.ca-switch,label.ca-tgl')]
      .filter((e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.opacity !== '0' && (r.width < 24 || r.height < 24); })
      .map((e) => { const r = e.getBoundingClientRect(); return `${e.tagName.toLowerCase()}.${e.className} "${(e.getAttribute('aria-label') || e.innerText || '').trim().slice(0, 30)}" ${Math.round(r.width)}x${Math.round(r.height)}`; }));
    const noRing = stops.filter((s) => !s.ring);
    out.push({ screen: name, n_stops: stops.length, stops, no_ring: noRing, unreachable, small });
    console.log(`${name.padEnd(15)} stops ${String(stops.length).padStart(3)}  no ring: ${noRing.map((s) => `${s.tag}[${s.name}]`).join(', ') || '-'}  not reached: ${unreachable.join(', ') || '-'}  under 24px: ${small.join(', ') || '-'}`);
    await ctx.close();
  }
} finally { await browser.close(); mock.stop(); }
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
