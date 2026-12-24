// Processing: stages from clip.json, progress, leave-and-come-back note, cancel (delete) or retry.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, panel, label, data, progress, banner, btn, confirmDialog, errorBanner } from '../ui.js';
import { pill } from '../tags.js';
import { NA, fmtSeconds } from '../format.js';

const STAGE_LABEL = { done: 'Done', run: 'Running', wait: 'Queued', failed: 'Failed', skipped: NA };
const STATE_TAG = { queued: ['Queued', 'ca-tag--off'], running: ['Running', 'ca-tag--off'], failed: ['Failed', ''] };

function stageRow(s, failed) {
  const li = h('li', { 'data-s': s.status === 'skipped' || s.status === 'failed' ? 'wait' : s.status, 'data-stage': s.id, 'data-status': s.status },
    h('span', null, s.label), s.status === 'done' && s.seconds !== null && s.seconds !== undefined ? h('span', { class: 'ca-data faint' }, fmtSeconds(s.seconds)) : null,
    s.status === 'failed' ? h('span', { class: 'ca-tag' }, 'Failed') : h('span', { class: 'ca-label' }, failed && s.status === 'wait' ? 'Not run' : STAGE_LABEL[s.status] || NA));
  if (s.status === 'skipped') li.style.color = 'var(--ink-faint)';
  return li;
}

// detail: the GET /clips/{id} answer. onChange(): ask the caller to reload (after retry).
export function draw(el, detail, { onRetry, onGone }) {
  const { clip, checks } = detail;
  const failed = clip.state === 'failed';
  const tag = STATE_TAG[clip.state] || ['Running', 'ca-tag--off'];
  const warns = (checks || []).filter((c) => c.result === 'warn');
  const pct = Math.round((clip.progress || 0) * 100);

  const del = async () => {
    const ok = await confirmDialog({ kicker: failed ? 'Delete clip' : 'Cancel processing', title: failed ? 'Delete this clip?' : 'Cancel and delete this clip?',
      text: 'The video and its results are removed from this machine. This cannot be undone.', confirmText: failed ? 'Delete' : 'Cancel and delete', cancelText: failed ? 'Cancel' : 'Keep processing' });
    if (!ok) return;
    // queued or running: POST /cancel stops the job and deletes the files (CONTRACT 0.1.3); failed: DELETE
    try { if (failed) await api.deleteClip(clip.id); else await api.cancelClip(clip.id); location.hash = '#/clips'; }
    catch (e) { el.prepend(errorBanner(e)); }
  };

  el.replaceChildren(
    pageHead(clip.original_filename, 'Processing', h('span', { class: `ca-tag ${tag[1]}`.trim(), 'data-testid': 'state-tag' }, tag[0])),
    h('div', { class: 'cols' },
      h('div', { style: 'flex:2 1 520px;min-width:0' },
        panel('Progress', data(failed ? NA : `${pct}%`, 'muted'), progress(failed ? 0 : clip.progress, 'Processing progress'),
          h('ul', { class: 'ca-steps', style: 'margin-top:8px', 'data-testid': 'stages' }, clip.stages.map((s) => stageRow(s, failed))))),
      h('div', { style: 'flex:1 1 320px;min-width:0;display:flex;flex-direction:column;gap:16px' },
        failed ? banner('error', 'Could not process', `${clip.failure && clip.failure.message ? clip.failure.message : 'The clip failed.'} Retry or delete the clip.`) : null,
        failed ? null : banner('info', 'You can leave', 'Processing continues in the background. The clip shows as Processing in the list.'),
        !failed && clip.estimate ? h('div', { class: 'mrow', 'data-testid': 'estimate' }, h('span', null, 'Processing time'), h('span', { class: 'ca-data' }, `About ${clip.estimate.text} in total (estimate, this laptop only)`)) : null,
        ...warns.map((w) => banner('warn', w.label, w.detail)),
        h('div', { class: 'ca-row' },
          failed ? btn('Retry', { testid: 'retry', onClick: async () => { try { await api.retryClip(clip.id); onRetry(); } catch (e) { el.prepend(errorBanner(e)); } } }) : null,
          btn('Back to clips', { kind: 'ghost', href: '#/clips' }),
          btn(failed ? 'Delete' : 'Cancel and delete', { kind: 'danger', testid: 'cancel-delete', onClick: del })))));
}
