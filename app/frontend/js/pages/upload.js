import { h } from '../dom.js';
import { pageHead, empty } from '../ui.js';
export function render(el) { el.replaceChildren(pageHead('Clips', 'Clips'), empty('Clips page', 'Built in step F3')); }
