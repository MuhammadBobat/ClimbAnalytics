// Contract v0.1.1 front-end items (app/CONTRACT.md version note), against the mock API.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4609); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('v0.1.1: Cancel is a confirmed delete and is labelled "Cancel and delete"', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips/c_aaaa0005' });
  await page.locator('[data-testid=cancel-delete]').waitFor();
  assert.equal(await page.locator('[data-testid=cancel-delete]').innerText(), 'Cancel and delete');
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('v0.1.1: pelvis-speed chart tag follows pelvis_speed_median, Not available if it is missing', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips' });
  const r = await page.evaluate(async () => {
    const { seriesStatus } = await import('/js/tags.js');
    return [seriesStatus('pelvis_speed', [{ id: 'pelvis_speed_median', status: 'available' }]), seriesStatus('pelvis_speed', [{ id: 'pelvis_speed_mean', status: 'available' }]), seriesStatus('pelvis_speed', null)];
  });
  assert.deepEqual(r, ['available', 'not_available', 'not_available']);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('v0.1.1: filming guide says "5 s of empty wall first" (upload and method)', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/upload' });
  await page.getByText('5 s of empty wall first').first().waitFor();
  await page.goto(mock.base + '/#/method');
  // 0.10.0 (job 9, D-101): the Method page shows the filming guide of docs/FILMING_GUIDE.md, whose empty-wall line is this one
  await page.locator('[data-testid=filming-guide]', { hasText: 'Start each clip with about 5 seconds of empty wall' }).waitFor();
  assert.equal(await page.getByText('Empty wall at the start', { exact: true }).count(), 0);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('v0.1.1: Method page shows the catalogue (draft) and the tag meanings from GET /catalogue', async () => {
  await mock.reset('seeded');
  const cat = await (await fetch(mock.base + '/api/catalogue')).json();
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/method' });
  await page.locator('[data-section=measures]').click();
  await page.locator('[data-catalogue-measure]').first().waitFor();
  // 0.3.0: in the catalogue's groups, each group's shared explanation once, then each measure's own sentence
  assert.deepEqual(await page.locator('[data-catalogue-measure]').evaluateAll((a) => a.map((x) => x.dataset.catalogueMeasure)), cat.groups.flatMap((g) => g.measures));
  assert.equal(await page.locator('[data-testid=draft-note]').count(), 1);
  for (const g of cat.groups) {
    const text = await page.locator(`[data-group=${g.id}] [data-testid=group-explanation]`).innerText();
    for (const e of g.explanation) assert.ok(text.includes(e.text), `${g.id}: ${e.text}`);
  }
  const first = page.locator(`[data-catalogue-measure=${cat.measures[0].id}]`);
  assert.ok((await first.locator('[data-field=what_it_is]').innerText()).includes(cat.measures[0].what_it_is));   // 0.1.4 plain field
  await page.locator('[data-section=tags]').click();
  assert.deepEqual(await page.locator('[data-testid=tag-meaning]').allInnerTexts(), cat.tags.map((t) => t.meaning));
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('v0.1.1: the compare view takes its measures from the compare endpoint', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/routes/r_00000001' });
  const calls = []; page.on('request', (r) => { if (r.url().includes('/compare?')) calls.push(r.url()); });
  await page.locator('.ca-seg button', { hasText: 'Compare two' }).click();
  await page.locator('[data-testid=compare]').waitFor();
  assert.ok(calls.some((u) => /clips=c_aaaa0001,c_aaaa0002|clips=c_aaaa0001%2Cc_aaaa0002/.test(u)), `compare called with the two chosen clips: ${calls.join(' ')}`);
  const cmp = await (await fetch(mock.base + '/api/routes/r_00000001/compare?clips=c_aaaa0001,c_aaaa0002')).json();
  // 0.3.0: a measure marked shown_with sits in its partner's row (data-also), not in a row of its own
  const cat = await (await fetch(mock.base + '/api/catalogue')).json();
  const shownWith = new Set(cat.measures.filter((m) => m.shown_with).map((m) => m.id));
  const hidden = new Set(cat.groups.filter((g) => g.hidden).flatMap((g) => g.measures));   // tips follow-up (OD-41): pause group hidden
  assert.equal(await page.locator('[data-side="0"] [data-measure]').count(), cmp.clips[0].measures.filter((m) => !shownWith.has(m.id) && !hidden.has(m.id)).length);
  for (const id of shownWith) assert.equal(await page.locator(`[data-side="0"] [data-also~="${id}"]`).count(), 1);
  assert.deepEqual(errors, []);
  await ctx.close();
});
