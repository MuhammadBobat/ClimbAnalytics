// One clip: shows Processing (queued, running, failed) or Review (done). Polls while the job runs.
import { api } from '../api.js';
import { pageHead, errorBanner } from '../ui.js';
import { draw } from './processing.js';

export async function render(el, { id }, alive) {
  let timer = null, stopped = false, reviewCleanup = null, mode = null;

  async function load() {
    if (stopped) return;
    let detail;
    try { detail = await api.getClip(id); }
    catch (e) {
      if (!alive() || stopped) return;
      el.replaceChildren(pageHead('Clip', e.status === 404 ? 'No such clip' : 'Clip'), errorBanner(e, e.status === 404 ? null : load));
      return;
    }
    if (!alive() || stopped) return;
    if (detail.clip.state === 'done') {
      if (mode === 'review') return;
      mode = 'review';
      const { render: review } = await import('./review.js');
      if (!alive() || stopped) return;
      reviewCleanup = await review(el, detail, alive, load);
      return;
    }
    mode = 'processing';
    draw(el, detail, { onRetry: load, onGone: () => { location.hash = '#/clips'; } });
    timer = setTimeout(load, 1000);
  }
  await load();
  return () => { stopped = true; clearTimeout(timer); if (typeof reviewCleanup === 'function') reviewCleanup(); };
}
