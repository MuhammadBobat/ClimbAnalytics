// Clips list: rows, empty state, failed and warning rows. Polls while something is processing.
import { h } from '../dom.js';
import { api } from '../api.js';
import { pageHead, empty, btn, banner, errorBanner, confirmDialog } from '../ui.js';
import { pill, outcomeTag } from '../tags.js';
import { fmtDate, fmtSeconds, NA } from '../format.js';

export function clipTag(c) {
  if (c.state === 'failed') return pill('Failed', '');
  if (c.state === 'queued' || c.state === 'running') return pill('Processing', 'ca-tag--off');
  if (c.warnings_count > 0) return pill(`${c.warnings_count} warning${c.warnings_count > 1 ? 's' : ''}`, 'ca-tag--warn');
  return pill('Ready', 'ca-tag--ok');
}

export async function render(el, _p, alive) {
  const list = h('div', { 'data-testid': 'clip-list' });
  const head = h('div');
  el.replaceChildren(head, list);
  let timer = null, stopped = false;

  async function load() {
    let clips, routes;
    try { [clips, routes] = await Promise.all([api.listClips(), api.listRoutes().catch(() => [])]); }
    catch (e) { if (alive() && !stopped) { head.replaceChildren(pageHead('Clips', 'Clips')); list.replaceChildren(errorBanner(e, load)); } return; }
    if (!alive() || stopped) return;
    const rname = Object.fromEntries(routes.map((r) => [r.id, r.name]));
    head.replaceChildren(pageHead(`${clips.length} clip${clips.length === 1 ? '' : 's'}`, 'Clips', btn('Upload a clip', { href: '#/upload', testid: 'upload-btn' })));
    if (!clips.length) { list.replaceChildren(empty('No clips yet', 'Upload a clip to see its review', btn('Upload a clip', { href: '#/upload' }))); return; }

    const failures = {};
    await Promise.all(clips.filter((c) => c.state === 'failed').map(async (c) => { try { failures[c.id] = (await api.getClip(c.id)).clip.failure; } catch (e) { /* the banner falls back to a plain line */ } }));
    if (!alive() || stopped) return;

    list.replaceChildren(...clips.map((c) => {
      const thumb = c.thumb_url ? h('img', { class: 'ca-clip__thumb', src: api.url(`/clips/${c.id}/thumb`), alt: '', loading: 'lazy' }) : h('span', { class: 'ca-clip__thumb' });
      const row = h('a', { class: 'ca-clip', href: `#/clips/${c.id}`, 'data-clip': c.id, 'data-state': c.state, style: 'color:inherit' }, thumb,
        h('span', { class: 'ca-clip__main' },
          h('span', { style: 'display:block', class: 'break' }, c.original_filename),
          h('span', { class: 'ca-data muted' }, [c.route_id ? (rname[c.route_id] || NA) : 'No route', fmtDate(c.created_at), c.state === 'done' ? fmtSeconds(c.duration_s) : null].filter(Boolean).join(' \u00b7 '))),
        outcomeTag(c.outcome), clipTag(c));
      if (c.state !== 'failed') return row;
      const f = failures[c.id];
      return h('div', { 'data-failed': c.id }, row,
        banner('error', 'Could not process', `${f && f.message ? f.message : 'The clip failed.'} Retry or delete the clip.`),
        h('div', { class: 'ca-row', style: 'margin:12px 0 16px' },
          btn('Retry', { sm: true, testid: 'retry', onClick: async () => { try { await api.retryClip(c.id); location.hash = `#/clips/${c.id}`; } catch (e) { list.prepend(errorBanner(e)); } } }),
          btn('Delete', { sm: true, kind: 'ghost', testid: 'delete-failed', onClick: async () => {
            if (!(await confirmDialog({ kicker: 'Delete clip', title: 'Delete this clip?', text: 'The video and its results are removed from this machine. This cannot be undone.' }))) return;
            try { await api.deleteClip(c.id); await load(); } catch (e) { list.prepend(errorBanner(e)); } } })));
    }));
    if (clips.some((c) => c.state === 'queued' || c.state === 'running')) timer = setTimeout(load, 2500);
  }
  await load();
  return () => { stopped = true; clearTimeout(timer); };
}
