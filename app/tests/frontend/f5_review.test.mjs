import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, noHorizontalOverflow, openTab } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4605); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F5: review draws skeleton and CoM from frames, layers toggle, charts are linked to video time', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=overlay] line.v-limb:visible').first().waitFor();
  assert.equal(await page.locator('[data-testid=overlay] line.v-limb:visible').count() > 8, true);
  assert.ok(await page.locator('[data-testid=com-mark]').isVisible());
  // layer switches
  await openTab(page, 'layers');
  await page.locator('[data-layer-row=skeleton] label').click();
  await page.waitForFunction(() => getComputedStyle(document.querySelector('[data-layer=skeleton]')).display === 'none');
  await page.locator('[data-layer-row=com] label').click();
  await page.waitForFunction(() => getComputedStyle(document.querySelector('[data-layer=com]')).display === 'none');
  await page.locator('[data-layer-row=skeleton] label').click(); await page.locator('[data-layer-row=com] label').click();
  await page.waitForFunction(() => getComputedStyle(document.querySelector('[data-layer=skeleton]')).display !== 'none');
  // hold layers are not available in this version
  // job 7 (0.8.0): the hold layers are hidden unless the Settings switch for hold-based results is on (F12, F17)
  assert.equal(await page.locator('[data-layer-row=holds]').count(), 0);
  // seek by clicking the chart -> video time follows, cursor and timeline head follow
  const chart = page.locator('[data-testid=chart]');
  await chart.scrollIntoViewIfNeeded();
  const box = await chart.boundingBox();
  await page.mouse.click(box.x + box.width * ((60 + 0.5 * 520) / 600), box.y + box.height / 2);
  await page.waitForFunction(() => { const v = document.querySelector('video'); return Math.abs(v.currentTime - 6) < 0.3; }, null, { timeout: 5000 });
  await page.waitForFunction(() => /^[56](\.\d)? \/ 12 s$/.test(document.querySelector('[data-testid=time]').innerText));
  await page.waitForFunction(() => parseFloat(document.querySelector('.lane__head').style.left) > 40);
  const head = await page.locator('.lane__head').first().evaluate((e) => parseFloat(e.style.left));
  assert.ok(Math.abs(head - 50) < 3, `timeline head at ${head}%`);
  // seek by clicking the timeline
  await page.locator('[data-lane=traction]').scrollIntoViewIfNeeded();
  const lane = await page.locator('[data-lane=traction]').boundingBox();
  await page.mouse.click(lane.x + lane.width * 0.25, lane.y + lane.height / 2);
  await page.waitForFunction(() => Math.abs(document.querySelector('video').currentTime - 3) < 0.3);
  // overlay follows the frame: left wrist position from the data at ~3 s equals the drawn line end
  const f = await (await fetch(mock.base + '/api/clips/c_aaaa0001/frames')).json();
  const idx = Math.round((await page.locator('video').evaluate((v) => v.currentTime)) * f.fps);
  const wrist = await page.locator('[data-joint=left_wrist]').evaluate((c) => [parseFloat(c.getAttribute('cx')), parseFloat(c.getAttribute('cy'))]);
  assert.ok(Math.abs(wrist[0] - f.columns.left_wrist_x[idx]) < 12 && Math.abs(wrist[1] - f.columns.left_wrist_y[idx]) < 12, `wrist ${wrist} vs data`);
  // play and pause
  await page.locator('[data-testid=play]').click();
  await page.waitForFunction(() => !document.querySelector('video').paused);
  await page.locator('[data-testid=play]').click();
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F5: measures with tags where the status differs, only contract data, null shows Not available, banners, attempt, exports', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0002', allow: ['status of 501'] });  // the export probe expects a 501
  await page.locator('[data-measure]').first().waitFor();
  const api = await (await fetch(mock.base + '/api/clips/c_aaaa0002')).json();
  // 0.3.0: a measure marked shown_with sits in its partner's row (data-also), so it has no row of its own
  const cat = await (await fetch(mock.base + '/api/catalogue')).json();
  const shownWith = new Set(cat.measures.filter((m) => m.shown_with).map((m) => m.id));
  // tips follow-up (OD-41): a measure in a hidden catalogue group (the pauses, while the measure is checked) has no row
  const hidden = new Set(cat.groups.filter((g) => g.hidden).flatMap((g) => g.measures));
  assert.equal(await page.locator('[data-measure]').count(), api.measures.filter((m) => !shownWith.has(m.id) && !hidden.has(m.id)).length);
  for (const id of hidden) assert.equal(await page.locator(`[data-measure="${id}"]`).count(), 0, `${id} hidden`);
  for (const id of shownWith) assert.equal(await page.locator(`[data-also~="${id}"]`).count(), 1);
  for (const m of api.measures.filter((x) => !shownWith.has(x.id) && !hidden.has(x.id))) {
    const row = page.locator(`[data-measure=${m.id}]`);
    // ui-tidy-1228 (D-099): a row carries a tag only where its status is not the default (exploratory); the section's
    // one note says the default
    assert.equal(await row.locator('.ca-tag').count(), m.status === 'exploratory' ? 0 : 1, `tag on ${m.id}`);
    const shown = await row.locator('[data-testid=value]').innerText();
    if (m.value === null) { assert.equal(shown, 'Not available'); assert.equal(await row.locator('.ca-tag').getAttribute('data-status'), 'not_available'); }
    else assert.ok(shown.includes(String(Math.round(m.value * 1000) / 1000)) || shown.replace(/,/g, '').startsWith(String(Math.round(m.value * 1000) / 1000)), `${m.id}: ${shown} vs ${m.value}`);
  }
  assert.equal(await page.locator('[data-pane=measures] [data-status-note]').count(), 1, 'one default-status note in the Measures tab');
  // warnings from checks: banners, and review still opens
  const warnTitles = await page.locator('.ca-banner--warn .ca-banner__label').allInnerTexts();
  assert.ok(warnTitles.some((t) => /second person/i.test(t)) && warnTitles.some((t) => /empty wall/i.test(t)));
  // outcome and note save through PATCH (About this clip tab)
  await openTab(page, 'about');
  await page.locator('.ca-seg button', { hasText: 'Topped' }).first().click();
  await page.locator('[data-testid=note]').fill('Slipped at the top');
  await page.locator('[data-testid=note]').blur();
  await page.locator('[data-testid=saved]', { hasText: 'Saved' }).waitFor();
  const after = await (await fetch(mock.base + '/api/clips/c_aaaa0002')).json();
  assert.equal(after.clip.attempt.outcome, 'topped'); assert.equal(after.clip.attempt.note, 'Slipped at the top');
  // CSV works, PDF is shown disabled as unavailable, overlay shows the mock's 501 as unavailable (Export tab)
  await openTab(page, 'export');
  const [dl] = await Promise.all([page.waitForEvent('download'), page.locator('[data-testid=export-csv]').click()]);
  assert.match(dl.suggestedFilename(), /frames\.csv$/);
  const [pdf] = await Promise.all([page.waitForEvent('download'), page.locator('[data-testid=export-pdf]').click()]);   // phase 5: PDF on
  assert.match(pdf.suggestedFilename(), /_report\.pdf$/);
  await page.locator('[data-testid=export-overlay]').click();
  await page.locator('[data-testid=export-overlay][disabled]').waitFor();
  // delete asks first (About this clip tab)
  await openTab(page, 'about');
  await page.locator('[data-testid=delete-clip]').click();
  await page.locator('[data-testid=confirm-no]').click();
  assert.equal((await fetch(mock.base + '/api/clips/c_aaaa0002')).status, 200);
  await page.locator('[data-testid=delete-clip]').click();
  await page.locator('[data-testid=confirm-yes]').click();
  await page.waitForURL(/#\/clips$/);
  assert.equal((await fetch(mock.base + '/api/clips/c_aaaa0002')).status, 404);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F5: phone layout of the review does not overflow', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});
