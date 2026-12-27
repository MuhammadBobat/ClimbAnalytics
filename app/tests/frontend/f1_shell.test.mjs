import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage, noHorizontalOverflow } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4601); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F1: nav on desktop, tab bar on phone, router, theme toggle remembered', async () => {
  const d = await openPage(browser, { width: 1280, height: 800, base: mock.base });
  const { page } = d;
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'light', 'light is the default');
  assert.ok(await page.locator('.ca-nav').isVisible());
  assert.ok(!(await page.locator('.ca-tabbar').isVisible()), 'no tab bar on desktop');
  for (const [name, hash] of [['Routes', '#/routes'], ['Method', '#/method'], ['Settings', '#/settings'], ['Clips', '#/clips']]) {
    await page.locator('.ca-nav .nav-links a', { hasText: name }).click();
    assert.equal(new URL(page.url()).hash, hash);
    await page.locator(`.ca-nav .nav-links a[aria-current="page"]:text-is("${name}")`).waitFor();
  }
  await page.locator('[data-testid=theme-toggle]').click();
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
  await page.reload();
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark', 'choice kept after reload');
  assert.deepEqual(d.errors, []);
  await d.ctx.close();

  const p = await openPage(browser, { width: 390, height: 844, base: mock.base });
  assert.ok(await p.page.locator('.ca-tabbar').isVisible(), 'tab bar on phone');
  assert.ok(!(await p.page.locator('.ca-nav').isVisible()), 'no top nav on phone');
  assert.equal(await p.page.locator('.ca-tabbar a').count(), 4);
  assert.ok(await noHorizontalOverflow(p.page));
  await p.page.locator('.ca-tabbar a', { hasText: 'Settings' }).click();
  assert.equal(new URL(p.page.url()).hash, '#/settings');
  assert.deepEqual(p.errors, []);
  await p.ctx.close();
});

test('F1: mock API answers the contract endpoints', async () => {
  const get = async (p) => (await fetch(mock.base + '/api' + p));
  const clips = await (await get('/clips')).json();
  assert.ok(clips.length >= 4 && clips[0].id.startsWith('c_'));
  const d = await (await get('/clips/c_aaaa0001')).json();
  assert.equal(d.clip.source, 'synthetic');
  assert.ok(d.measures.length > 0 && d.measures.every((m) => ['available', 'exploratory', 'reference', 'not_available'].includes(m.status)));
  const f = await (await get('/clips/c_aaaa0001/frames')).json();
  assert.equal(f.columns.t_s.length, f.n_frames);
  const r = await get('/clips/c_aaaa0001/video'); assert.equal(r.headers.get('content-type'), 'video/mp4');
  assert.equal((await get('/clips/c_aaaa0001/export/pdf')).status, 200);   // contract 0.1.5: the PDF exists
  assert.equal((await get('/nope')).status, 404);
});
