import { startDrop, leaveDone } from './drop.js';
import { loadRegistry, startList } from './list.js';
import { $ } from './shared.js';

function route() {
  const list = location.hash === '#certifications';
  $('list').hidden = !list; $('drop').hidden = list;
  $('nl').toggleAttribute('aria-current', list); $('nd').toggleAttribute('aria-current', !list);
  if (!list) leaveDone();
  scrollTo(0, 0);
}
addEventListener('hashchange', route);

startList();
await Promise.all([loadRegistry(), startDrop()]);
route();
