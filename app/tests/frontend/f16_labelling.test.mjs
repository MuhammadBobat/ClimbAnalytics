// Labelling job 6 (contract 0.7.0): the hidden labelling page. Not in the navigation; reached by #/labelling only. The guess
// stays hidden until the first pass ends; after it, a save without a reason is refused and a save with one is kept as a post hoc
// revision; a new labelling starts empty and hides the earlier one. Mock API, synthetic data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { startMock, launch, openPage } from './lib.mjs';

let mock, browser;
test.before(async () => { mock = await startMock(4616); browser = await launch(); });
test.after(async () => { await browser?.close(); mock?.stop(); });

test('F16a: the labelling page is not in the navigation', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/clips' });
  await page.locator('[data-nav=clips]').first().waitFor();
  const hrefs = await page.$$eval('a', (as) => as.map((a) => a.getAttribute('href') || ''));
  assert.ok(!hrefs.some((x) => x.includes('labelling')), 'no link to the labelling page');
  await page.goto(mock.base + '/#/labelling');
  await page.locator('[data-testid=open-labelling]').first().waitFor();
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('F16b: first pass, guess hidden, reveal, reason required, post hoc revision, re-label', async () => {
  await mock.reset('seeded');
  const { page, errors, ctx } = await openPage(browser, { width: 1280, height: 900, base: mock.base, hash: '#/labelling/c_aaaa0001', allow: ['400', '409'] });
  await page.locator('[data-testid=start-labelling]').click();
  await page.locator('[data-testid=set-start_s]').waitFor();
  assert.equal(await page.locator('[data-testid=guess] .mrow').count(), 0, 'guess hidden during the first pass');
  // find holds, add one contact and one pause, set start
  await page.locator('[data-testid=find-holds]').click();
  await page.locator('[data-testid=lab-hold-map] polygon').first().waitFor();
  await page.locator('[data-testid=frame-fwd]').click();
  await page.locator('[data-testid=set-start_s]').click();
  await page.locator('[data-testid=lab-hold-map] polygon').first().dispatchEvent('click');
  assert.match(await page.locator('[data-testid=picked-hold]').innerText(), /Hold 0 picked/);
  await page.locator('[data-testid=contact-start]').click();
  for (let i = 0; i < 5; i++) await page.locator('[data-testid=frame-fwd]').click();
  await page.locator('[data-testid=contact-end]').click();
  await page.locator('[data-testid=add-contact]').click();
  await page.locator('[data-testid=pause-start]').click();
  for (let i = 0; i < 5; i++) await page.locator('[data-testid=frame-fwd]').click();
  await page.locator('[data-testid=pause-end]').click();
  await page.locator('[data-testid=add-pause]').click();
  assert.equal(await page.locator('[data-testid=contact-list] [data-contact]').count(), 1);
  // reveal (saves first)
  await page.locator('[data-testid=reveal]').click();
  await page.locator('[data-testid=confirm-yes]').click();
  await page.locator('[data-testid=guess-contacts-na]').waitFor();
  const lab1 = await (await fetch(`${mock.base}/api/labelling/clips/c_aaaa0001`)).json();
  assert.ok(lab1.current.guess_seen_at, 'the server recorded that the guess was seen');
  assert.equal(lab1.current.contacts.length, 1, 'the first pass was saved before the reveal');
  assert.equal(lab1.current.revisions.length, 0, 'no revision for the first pass');
  // a change without a reason is refused; with a reason it is a post hoc revision
  await page.locator('[data-testid=remove-pause]').click();
  await page.locator('[data-testid=save-labelling]').click();
  await page.locator('[data-testid=lab-msg] [data-kind=error]').waitFor();
  await page.locator('[data-testid=reason]').fill('Not a real pause: the right foot moves to a new hold.');
  await page.locator('[data-testid=save-labelling]').click();
  await page.waitForFunction(() => document.querySelector('[data-testid=save-state]').textContent === 'Saved');
  const lab2 = await (await fetch(`${mock.base}/api/labelling/clips/c_aaaa0001`)).json();
  assert.equal(lab2.current.revisions.length, 1);
  assert.equal(lab2.current.revisions[0].post_hoc, true);
  assert.equal(lab2.current.revisions[0].field, 'pauses');
  // re-label: a new, empty labelling; the earlier one is kept and not shown
  await page.locator('[data-testid=relabel]').click();
  await page.locator('[data-testid=confirm-yes]').click();
  await page.waitForFunction(() => /^L2/.test(document.querySelector('[data-testid=labelling-id]')?.textContent || ''));
  assert.match(await page.locator('[data-testid=labelling-id]').innerText(), /1 earlier labelling kept, not shown/i);
  assert.equal(await page.locator('[data-testid=contact-list] [data-contact]').count(), 0, 'the new labelling starts empty');
  assert.ok(await page.locator('[data-testid=reveal]').count(), 'the guess is hidden again in the new pass');
  const lab3 = await (await fetch(`${mock.base}/api/labelling/clips/c_aaaa0001`)).json();
  assert.equal(lab3.labellings.length, 2);
  assert.equal(lab3.current.prior_guess_seen, true);
  assert.deepEqual(errors.filter((e) => !/status of 400/.test(e)), []);
  await ctx.close();
});
