// One clip: shows Processing (queued, running, failed) or Review (done). Polls while the job runs.
import { api } from '../api.js';
import { h } from '../dom.js';
import { pageHead, errorBanner, btn, confirmDialog } from '../ui.js';
import { draw } from './processing.js';

export async function render(el, { id }, alive) {
  let timer = null, stopped = false, reviewCleanup = null, mode = null;

  async function load() {
    if (stopped) return;
    let detail;
    try { detail = await api.getClip(id); }
    catch (e) {
      if (!alive() || stopped) return;
      el.replaceChildren(pageHead('Clip', e.status === 404 ? 'No such clip' : 'Clip'), errorBanner(e, e.status === 404 ? null : load),
        e.status === 404 ? h('div', { style: 'margin-top:16px' }, btn('Back to clips', { href: '#/clips' }))
          : e.code === 'damaged_file' ? h('div', { class: 'ca-row', style: 'margin-top:16px' }, btn('Back to clips', { kind: 'ghost', href: '#/clips' }),
            btn('Delete this clip', { kind: 'danger', testid: 'delete-damaged', onClick: async () => {
              const ok = await confirmDialog({ kicker: 'Delete clip', title: 'Delete this clip?', text: 'The video and its results are removed from this machine. This cannot be undone.' });
              if (!ok) return;
              try { await api.deleteClip(id); location.hash = '#/clips'; } catch (e2) { el.append(errorBanner(e2)); } } })) : null);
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
