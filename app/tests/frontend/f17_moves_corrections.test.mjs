// Job 7 (contract 0.8.0): the Moves tab and the climber's corrections, against the mock API with stand-in move data for
// c_aaaa0001 (synthetic, no accuracy meaning). Checks the wiring from the DOM: hidden by default behind the Settings switch;
// hands numbered, feet not and flagged; hover lights one hold and darkens the rest; start and end, route and move corrections
// marked Corrected by you and undone; the export rows. The real rules and numbers are tested in the back end.
// ui-tidy-1228 (contract 0.9.0; D-098, D-099): one Corrections section, collapsed by default; one set of headline numbers
// (the corrected window when one is saved), marked once; the hold-based parts carry one "Exploratory and unvalidated" line.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, openTab, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4617); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });
const hold = (on) => fetch(mock.base + '/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ show_hold_results: on }) });

const openCorr = async (page) => { if ((await page.locator('[data-testid=corr-edit]').getAttribute('aria-expanded')) !== 'true') await page.locator('[data-testid=corr-edit]').click(); await page.locator('[data-testid=corrections-form]:not([hidden])').waitFor(); };

test('F17a: hold-based results are hidden by default; the Corrections section is always there', async () => {
  await mock.reset('holds');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  assert.equal(await page.locator('[data-tab=moves]').count(), 0, 'no Moves tab');
  await openTab(page, 'layers');
  assert.equal(await page.locator('[data-layer-row=holds]').count(), 0, 'no hold layers');
  assert.equal(await page.locator('[data-testid=route-check]').count(), 0, 'no route check');
  await page.locator('[data-testid=corrections-panel]').waitFor();
  assert.equal(await page.locator('[data-testid=correct-open]').count(), 0, 'no loose button repeating the section title');
  assert.equal(await page.locator('[data-testid=corrections-form]').isHidden(), true, 'collapsed by default');
  assert.equal(await page.locator('[data-testid=corr-summary]').innerText(), 'Nothing corrected.');
  await openCorr(page);
  assert.equal(await page.locator('[data-testid=corr-window]').count(), 1);
  assert.equal(await page.locator('[data-testid=corr-moves]').count(), 0, 'no move corrections while the switch is off');
  assert.equal(await page.locator('[data-testid=corr-route]').count(), 0);
  await page.goto(mock.base + '/#/settings');
  await page.locator('[data-testid=hold-toggle]').waitFor();
  assert.equal(await page.locator('[data-testid=hold-toggle] input').isChecked(), false);
  assert.match(await page.locator('[data-testid=hold-toggle-note]').innerText(), /For testing only/);
  assert.match(await page.locator('[data-testid=hold-toggle]').locator('xpath=ancestor::div[contains(@class,"ca-panel")]').innerText(), /Exploratory and unvalidated/i);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F17b: with the switch on: one list in time order, hands numbered, feet not and flagged; hover lights the hold', async () => {
  await mock.reset('holds'); await hold(true);
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  await openTab(page, 'moves');
  const pane = page.locator('[data-pane=moves]');
  assert.match(await pane.innerText(), /Exploratory and unvalidated/i);
  assert.equal(await pane.locator('.ca-tag', { hasText: /^Exploratory$/ }).count(), 0, 'one status line, not two tags');
  assert.deepEqual(await page.$$eval('[data-testid=moves-table] thead th', (t) => t.map((x) => x.textContent)), ['Move', 'Hand', 'Grasp time', 'Reach time', 'Time on the previous hold', 'Reliability']);
  assert.deepEqual(await page.$$eval('[data-testid=move-row]', (r) => r.map((x) => x.dataset.number)), ['1', '2', '3'], 'hands only, numbered');
  await page.locator('[data-testid=moves-view] button[data-value=all]').click();
  const rows = await page.$$eval('[data-testid=move-row]', (r) => r.map((x) => [x.dataset.limb, x.dataset.number, x.querySelector('[data-testid=reliability]').textContent]));
  assert.deepEqual(rows.map((r) => r[0]), ['left_wrist', 'left_ankle', 'right_wrist', 'left_wrist'], 'time order with feet');
  assert.equal(rows[1][1], '', 'a foot row has no number');
  assert.match(rows[1][2], /Lower reliability/);
  // hover: the hold the move goes to is lit, the rest darkened; leaving clears it
  const row = page.locator('[data-testid=move-row][data-key="right_wrist@3.600"]');
  await row.hover();
  await page.waitForFunction(() => document.querySelector('[data-testid=hold-focus]').style.display === '');
  assert.equal(await page.locator('[data-testid=hold-focus]').getAttribute('data-hold'), '4');
  assert.match(await page.locator('[data-testid=focus-shade]').getAttribute('d'), /^M0 0H\d+V\d+H0Z M/);
  await page.mouse.move(5, 5);
  await page.waitForFunction(() => document.querySelector('[data-testid=hold-focus]').style.display === 'none');
  // keyboard focus does the same
  await row.focus();
  assert.equal(await page.locator('[data-testid=hold-focus]').getAttribute('data-hold'), '4');
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F17c: correcting the start and end makes it the headline basis, marked once; undo goes back', async () => {
  await mock.reset('holds'); await hold(true);
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  const whole = await page.locator('[data-measure=pelvis_speed_median] [data-testid=value]').innerText();
  await openCorr(page);
  assert.match(await page.locator('[data-testid=win-app]').innerText(), /from the holds: 0\.4/);
  await page.locator('[data-testid=win-start]').fill('2.5');
  await page.locator('[data-testid=win-end]').fill('6');
  await page.locator('[data-testid=win-save]').click();
  await page.locator('[data-testid=confirm-save]', { hasText: 'Saved' }).waitFor();
  assert.equal(await page.locator('[data-testid=corrected-banner]').count(), 0, 'no separate banner');
  assert.equal(await page.locator('[data-testid=corr-summary]').innerText(), 'Start and end corrected: 2.5 s to 6 s');
  await openTab(page, 'measures');
  // one set of headline numbers: the window's; the whole-clip value is not shown beside it
  assert.notEqual(await page.locator('[data-measure=pelvis_speed_median] [data-testid=value]').innerText(), whole);
  assert.equal(await page.locator('[data-testid=corrected-value]').count(), 0, 'no per-row corrected line');
  assert.match(await page.locator('[data-testid=basis-note]').innerText(), /^\* Based on your corrected start and end \(2\.5 s to 6 s\)$/);
  assert.match(await page.locator('[data-pane=measures] .ca-panel__head').first().textContent(), /Measures \*/);
  const corrMarks = await page.$$eval('*', (all) => all.filter((e) => e.offsetParent !== null && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim() === 'Corrected by you')).length);
  assert.equal(corrMarks, 1, 'one Corrected by you label on the headline block');
  // the charts keep the whole clip and shade the window
  assert.equal(await page.locator('[data-testid=chart-shade]').first().getAttribute('visibility'), 'visible');
  assert.match(await page.locator('[data-testid=shade-note]').innerText(), /2\.5 s to 6 s/);
  await openTab(page, 'moves');
  assert.match(await page.locator('[data-testid=moves-summary] [data-summary=climb_start]').innerText(), /2\.5 s \(set by you\)[\s\S]*Corrected by you/i);
  assert.deepEqual(await page.$$eval('[data-testid=move-row]', (r) => r.map((x) => x.dataset.number)), ['', '1', '2'], 'the move grasped before your start is not numbered');
  await page.locator('[data-testid=win-undo]').click();
  await page.waitForFunction(() => document.querySelector('[data-testid=corr-summary]').textContent === 'Nothing corrected.');
  await openTab(page, 'measures');
  assert.equal(await page.locator('[data-measure=pelvis_speed_median] [data-testid=value]').innerText(), whole, 'undo restores the whole-clip headline');
  assert.equal(await page.locator('[data-testid=basis-note]').isHidden(), true);
  assert.equal(await page.locator('[data-testid=chart-shade]').first().getAttribute('visibility'), 'hidden');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F17d: merge and remove moves, the route screen, exports, undo all', async () => {
  await mock.reset('holds'); await hold(true);
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  await openTab(page, 'moves');
  await page.locator('[data-testid=moves-edit]').click();
  await page.locator('[data-select="left_wrist@1.600"]').check();
  await page.locator('[data-select="left_wrist@5.000"]').check();
  await page.locator('[data-testid=moves-merge]').click();
  await page.locator('[data-select="right_wrist@3.600"]').check();
  await page.locator('[data-testid=moves-remove]').click();
  assert.match(await page.locator('[data-testid=moves-pending]').innerText(), /To remove: 1\. Merges: 1\. Added: 0\./);
  const put = page.waitForRequest((r) => r.method() === 'PUT' && r.url().endsWith('/corrections/moves'));
  await page.locator('[data-testid=moves-save]').click();
  assert.deepEqual(JSON.parse((await put).postData()), { remove: ['right_wrist@3.600'], merge: [['left_wrist@1.600', 'left_wrist@5.000']], add: [] });
  await page.locator('[data-testid=moves-table]').waitFor();
  const rows = await page.$$eval('[data-testid=move-row]', (r) => r.map((x) => [x.dataset.key, x.dataset.number, !!x.querySelector('[data-corrected]')]));
  assert.deepEqual(rows, [['left_wrist@1.600+left_wrist@5.000', '1', true]]);
  assert.match(await page.locator('[data-testid=moves-summary] [data-summary=hand_moves]').innerText(), /1[\s\S]*Corrected by you/i);
  await openTab(page, 'export');
  assert.equal(await page.locator('[data-export-row=corrections]').count(), 1);
  assert.equal(await page.locator('[data-export-row=moves]').count(), 1);
  const exp = await (await fetch(mock.base + '/api/clips/c_aaaa0001/export/corrections')).json();
  assert.equal(exp.kind, 'climber_correction'); assert.equal(exp.not_a_label, true);
  // the route screen says what a route correction changes
  await openCorr(page);
  await page.locator('[data-testid=corr-route-open]').click();
  await page.locator('[data-testid=hold-map] polygon').first().waitFor();
  await page.locator('[data-testid=hold-map] polygon[data-hold="4"]').click();
  await page.locator('[data-testid=save-route]').click();
  await page.locator('[data-testid=route-msg]', { hasText: /Corrected by you/i }).waitFor();
  await page.goto(mock.base + '/#/clips/c_aaaa0001');
  await page.locator('[data-testid=chart]').waitFor();
  assert.match(await page.locator('[data-testid=corr-summary]').innerText(), /Route holds corrected/);
  await openCorr(page);
  await page.locator('[data-testid=undo-all]').click();
  await page.waitForFunction(() => document.querySelector('[data-testid=corr-summary]').textContent === 'Nothing corrected.');
  await openTab(page, 'moves');
  assert.deepEqual(await page.$$eval('[data-testid=move-row]', (r) => r.map((x) => x.dataset.number)), ['1', '2', '3']);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F17e: switch on, clip without hold data: the Moves tab says Not available; phone width has no sideways scroll', async () => {
  await mock.reset('holds'); await hold(true);
  const { page, errors, ctx } = await openPage(browser, { width: 390, height: 844, base: mock.base, hash: '#/clips/c_aaaa0002' });
  await page.locator('[data-testid=chart]').waitFor();
  await openTab(page, 'moves');
  assert.match(await page.locator('[data-pane=moves]').innerText(), /Not available[\s\S]*five settings/i);
  await openCorr(page);
  assert.equal(await page.locator('[data-testid=corr-moves]').count(), 0);
  assert.ok(await noHorizontalOverflow(page));
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F17f: layout by DOM boxes: the collapsed line is one row, Saved sits beside Save and clears itself, Undo in the line', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0001' });
  await page.locator('[data-testid=chart]').waitFor();
  const box = (sel) => page.locator(sel).first().boundingBox();
  // one line: the title, the summary and Edit sit on one row (their vertical centres agree)
  const mids = [];
  for (const sel of ['#corr-h', '[data-testid=corr-summary]', '[data-testid=corr-edit]']) { const b = await box(sel); mids.push(b.y + b.height / 2); }
  assert.ok(Math.max(...mids) - Math.min(...mids) < 12, `the collapsed section is one row (${mids.map((m) => m.toFixed(0)).join(', ')})`);
  await openCorr(page);
  await page.locator('[data-testid=win-start]').fill('1.2');
  await page.locator('[data-testid=win-end]').fill('10.55');
  await page.locator('[data-testid=win-save]').click();
  const ok = page.locator('[data-testid=confirm-save]');
  await ok.filter({ hasText: 'Saved' }).waitFor();
  const [b, c] = [await box('[data-testid=win-save]'), await ok.boundingBox()];
  assert.ok(c.x >= b.x + b.width - 1 && c.x - (b.x + b.width) < 40, 'Saved is just right of the Save button');
  assert.ok(Math.abs((c.y + c.height / 2) - (b.y + b.height / 2)) < 12, 'on the same row');
  assert.equal(await page.locator('.ca-banner', { hasText: 'Saved' }).count(), 0, 'no large Saved box');
  assert.equal(await page.locator('[data-testid=corr-summary]').innerText(), 'Start and end corrected: 1.2 s to 10.55 s');
  assert.equal(await page.locator('[data-testid=corr-undo]').count(), 1, 'Undo in the collapsed line');
  await page.waitForFunction(() => document.querySelector('[data-testid=confirm-save]').textContent === '', null, { timeout: 8000 });
  assert.equal(await page.locator('[data-testid=win-start]').inputValue(), '1.2', 'the form is not redrawn when the confirmation clears');
  // the expanded form: Save and Back to the app's version once each, then Undo all corrections
  for (const t of ['win-save', 'win-undo', 'undo-all', 'win-start-now', 'win-end-now']) assert.equal(await page.locator(`[data-testid=${t}]`).count(), 1, t);
  // About tab: the lines use the same basis, marked once; one default-status note per section
  await openTab(page, 'about');
  assert.match(await page.locator('[data-testid=lines-basis-note]').innerText(), /1\.2 s to 10\.55 s/);
  assert.equal(await page.locator('[data-testid=lines-status-note]').count(), 1);
  assert.equal(await page.locator('[data-testid=page-status-note]').count(), 1);
  // the Route page: the corrected attempt carries an asterisk, and comparing it with a whole-clip attempt warns
  await page.goto(mock.base + '/#/routes/r_00000001');
  await page.locator('[data-testid=attempts]').waitFor();
  assert.match(await page.locator('[data-testid=basis-note]').innerText(), /\* Based on your corrected start and end/);
  await page.locator('text=Compare two').first().click();
  await page.locator('[data-testid=compare]').waitFor();
  const sides = await page.$$eval('[data-side] .ca-panel__head', (hs) => hs.map((x) => x.textContent));
  const ids = await page.$$eval('select[data-testid=cmp-0], select[data-testid=cmp-1]', (o) => o.map((x) => x.value));
  assert.ok(ids.includes('c_aaaa0001') && ids.some((x) => x !== 'c_aaaa0001'), 'the corrected attempt is compared with a whole-clip one');
  assert.ok(sides.some((t) => /Measures \*/.test(t)) && sides.some((t) => /^Measures$/.test(t.trim())));
  assert.match(await page.locator('[data-testid=compare-caution]').innerText(), /different bases/);   // D-102: a line of the one warning
  assert.deepEqual(errors, []);
  await ctx.close();
});
