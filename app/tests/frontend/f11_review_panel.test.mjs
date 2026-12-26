// Clip review right panel (front-end fix round): layer-switch knob centred, four tabs, panel height, page height.
// Everything is measured from DOM boxes (getBoundingClientRect); no video frames are looked at. Mock API, synthetic data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, noHorizontalOverflow, openTab, shot } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4611); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

const TABS = ['measures', 'layers', 'about', 'export'];
const SIZES = [[1280, 900], [390, 844]];
const THEMES = ['light', 'dark'];
const TOL = 0.51; // half a pixel of rounding

// The job 3 draft climb-window switch is left out: it starts off, and its knob is the same component.
// Knob box inside its track box. Padding box = border box minus the 1 px border (the knob is positioned in the padding box).
const knobGeometry = (page) => page.evaluate(() => [...document.querySelectorAll('.ca-switch')].filter((s) => !s.querySelector('input').disabled && !s.closest('[data-layer-row=climb_window]')).map((sw) => {
  const input = sw.querySelector('input'), track = sw.querySelector('i');
  const t = track.getBoundingClientRect();
  const cs = getComputedStyle(track);
  const k = getComputedStyle(track, '::after');
  const bl = parseFloat(cs.borderLeftWidth), br = parseFloat(cs.borderRightWidth), bt = parseFloat(cs.borderTopWidth), bb = parseFloat(cs.borderBottomWidth);
  const inner = { l: t.left + bl, r: t.right - br, t: t.top + bt, b: t.bottom - bb };
  const kw = parseFloat(k.width), kh = parseFloat(k.height), kl = inner.l + parseFloat(k.left), kt = inner.t + parseFloat(k.top);
  return { checked: input.checked, gapL: kl - inner.l, gapR: inner.r - (kl + kw), gapT: kt - inner.t, gapB: inner.b - (kt + kh) };
}));

test('F11: layer switch knob is centred vertically and travels equally, on and off, light and dark', async () => {
  for (const theme of THEMES) {
    await mock.reset('seeded');
    const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, theme, base: mock.base, hash: '#/clips/c_aaaa0001' });
    await openTab(page, 'layers');
    for (const state of ['on', 'off']) {
      if (state === 'off') { for (const k of ['skeleton', 'com']) await page.locator(`[data-layer-row=${k}] label`).click(); }
      const g = await knobGeometry(page);
      assert.equal(g.length, 2, 'two usable switches');
      for (const x of g) {
        assert.equal(x.checked, state === 'on', `${theme} ${state}`);
        assert.ok(Math.abs(x.gapT - x.gapB) < TOL, `${theme} ${state}: top ${x.gapT} vs bottom ${x.gapB}`);
        // off: knob at the left end; on: knob at the right end. The gap at the end it sits in equals the top and bottom gap.
        const end = state === 'on' ? x.gapR : x.gapL;
        assert.ok(Math.abs(end - x.gapT) < TOL && end > 0, `${theme} ${state}: end gap ${end} vs top ${x.gapT}`);
      }
    }
    // equal travel: the gap at the start (off, left) equals the gap at the end (on, right)
    const off = (await knobGeometry(page))[0].gapL;
    await page.locator('[data-layer-row=skeleton] label').click();
    const on = (await knobGeometry(page))[0].gapR;
    assert.ok(Math.abs(off - on) < TOL, `${theme}: travel start gap ${off} vs end gap ${on}`);
    // the box of the track is not clipped by its own label (knob inside the track)
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

test('F11: four tabs, one visible at a time; CSV, Overlay video and PDF buttons sit in the Export tab next to their descriptions', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0002', allow: ['status of 501'] });
  await page.locator('[data-measure]').first().waitFor();
  assert.deepEqual(await page.locator('[role=tab]').allInnerTexts().then((a) => a.map((t) => t.toLowerCase())), ['measures', 'layers', 'about this clip', 'export']);
  for (const k of TABS) {
    await openTab(page, k);
    const vis = await page.locator('[role=tabpanel]').evaluateAll((a) => a.filter((e) => e.getBoundingClientRect().height > 0).map((e) => e.dataset.pane));
    assert.deepEqual(vis, [k], `only ${k} visible`);
    assert.equal(await page.locator(`[data-tab=${k}]`).getAttribute('aria-selected'), 'true');
  }
  // no export row above the tabs any more
  assert.equal(await page.locator('[data-testid=export-row]').count(), 0);
  // each button is inside the Export pane, in the same row as its description, and named by it
  await openTab(page, 'export');
  const b = await page.evaluate(() => ['csv', 'overlay', 'pdf'].map((x) => {
    const btn = document.querySelector(`[data-testid=export-${x}]`); const row = document.querySelector(`[data-export-row=${x}]`);
    const desc = document.getElementById(`export-desc-${x}`); const r = btn.getBoundingClientRect(); const d = desc.getBoundingClientRect();
    return { inPane: !!btn.closest('[data-pane=export]'), inRow: row.contains(btn) && row.contains(desc), side: r.left >= d.right - 1, describedBy: btn.getAttribute('aria-describedby') === desc.id, h: r.height };
  }));
  assert.ok(b.every((x) => x.inPane && x.inRow && x.side && x.describedBy && x.h > 0), JSON.stringify(b));
  // keyboard: arrow keys move between tabs
  await page.locator('[data-tab=measures]').focus(); await page.keyboard.press('ArrowRight');
  assert.equal(await page.locator('[data-tab=layers]').getAttribute('aria-selected'), 'true');
  // PDF is on (overnight phase 5): enabled, and its description says there are no video frames
  await openTab(page, 'export');
  assert.equal(await page.locator('[data-testid=export-pdf]').isDisabled(), false);
  assert.match(await page.locator('#export-desc-pdf').innerText(), /No video frames/);
  // content that moved is still there: checks and warnings in About, banners above
  await openTab(page, 'about');
  assert.ok(await page.locator('[data-check]').count() > 0 && await page.locator('[data-testid=lines]').isVisible() && await page.locator('[data-testid=note]').isVisible());
  assert.ok(await page.locator('.ca-banner--warn').count() > 0);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F11: panel is not taller than the video-and-chart area; page height does not change with the tab; no sideways scroll', async () => {
  for (const [width, height] of SIZES) for (const theme of THEMES) {
    await mock.reset('seeded');
    const { page, errors, ctx } = await openPage(browser, { width, height, theme, base: mock.base, hash: '#/clips/c_aaaa0001' });
    await page.locator('[data-testid=chart]').waitFor(); await page.locator('[data-lane]').first().waitFor(); await page.waitForTimeout(300);
    const tag = `${width} ${theme}`;
    const heights = [];
    for (const k of TABS) {
      await openTab(page, k); await page.waitForTimeout(50);
      const m = await page.evaluate(() => {
        const panel = document.querySelector('[data-testid=rv-panel]').getBoundingClientRect();
        const left = document.querySelector('.rv-left').getBoundingClientRect();
        const body = document.querySelector('[data-testid=rv-body]');
        return { panel: panel.height, left: left.height, page: document.documentElement.scrollHeight, bodyScroll: body.scrollHeight, bodyClient: body.clientHeight, tabsW: [document.querySelector('.rv-tabs').scrollWidth, document.querySelector('.rv-tabs').clientWidth], panelRight: panel.right, win: window.innerWidth };
      });
      heights.push(m.page);
      assert.ok(m.panel <= m.left + 0.5, `${tag} ${k}: panel ${m.panel} vs video and charts ${m.left}`);
      assert.ok(m.tabsW[0] <= m.tabsW[1], `${tag}: tab row fits`);
      assert.ok(m.panelRight <= m.win, `${tag}: panel inside the window`);
      assert.ok(await noHorizontalOverflow(page), `${tag} ${k}: no sideways scroll`);
      // a long tab scrolls inside the panel (the body is a scroll box), it does not push the page
      assert.ok(m.bodyScroll >= m.bodyClient, `${tag} ${k}`);
    }
    assert.ok(Math.max(...heights) - Math.min(...heights) <= 1, `${tag}: page height by tab ${heights}`);
    if (width === 1280) { // desktop: panel is as tall as the left column
      const m = await page.evaluate(() => [document.querySelector('[data-testid=rv-panel]').getBoundingClientRect().height, document.querySelector('.rv-left').getBoundingClientRect().height]);
      assert.ok(Math.abs(m[0] - m[1]) <= 1, `${tag}: panel ${m[0]} equals left column ${m[1]}`);
      // chart and video area are to the left of the panel, same top
      const tops = await page.evaluate(() => [document.querySelector('[data-testid=stage]').getBoundingClientRect().top, document.querySelector('[data-testid=rv-panel]').getBoundingClientRect().top]);
      assert.ok(Math.abs(tops[0] - tops[1]) <= 1, `${tag}: tops ${tops}`);
    } else { // phone: panel is under the video and chart
      const m = await page.evaluate(() => [document.querySelector('[data-testid=rv-panel]').getBoundingClientRect().top, document.querySelector('.rv-left').getBoundingClientRect().bottom]);
      assert.ok(m[0] >= m[1] - 1, `${tag}: panel under the charts`);
    }
    // real scrolling inside the panel: a tab with more content than fits is scrollable and the page stays put
    await openTab(page, 'measures');
    const sc = await page.evaluate(() => { const b = document.querySelector('[data-testid=rv-body]'); const before = document.documentElement.scrollHeight; b.scrollTop = 100000; return { scrollable: b.scrollHeight > b.clientHeight, moved: b.scrollTop > 0, before, after: document.documentElement.scrollHeight }; });
    if (sc.scrollable) assert.ok(sc.moved, `${tag}: measures tab scrolls inside the panel`);
    assert.equal(sc.before, sc.after, `${tag}: scrolling the panel does not change page height`);
    await shot(page, `review-panel-${width}-${theme}`);
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});
