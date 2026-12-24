import { pageHead, empty } from '../ui.js';
export async function render(el, detail) { el.replaceChildren(pageHead(detail.clip.original_filename, 'Clip review'), empty('Review', 'Built in step F5')); }
