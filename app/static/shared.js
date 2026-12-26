export const $ = id => document.getElementById(id);
export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
// Certification and provider names match without capitals, spacing and punctuation. The server does the same in registry.py.
export const label = s => s.toLowerCase().replace(/[^\p{L}\p{N}+#]+/gu, ' ').trim();
export const byAlphabet = (a, b) => a.localeCompare(b);

// Dates are plain YYYY-MM-DD text, read in local time.
const parse = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
export const fmt = s => s ? parse(s).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
export const daysLeft = s => { const t = new Date(); t.setHours(0, 0, 0, 0); return Math.round((parse(s) - t) / 864e5); };

export const data = { held: [], known: [], categories: [] };  // the registry, filled by list.js

export async function api(path, options) {
  let r;
  try { r = await fetch('/api/' + path, options); }
  catch { throw new Error('The server can’t be reached. Check that it is still running.'); }
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Some details weren’t accepted. Check them and try again.');
  return body;
}

// One live connection for the whole page. The browser reconnects by itself, and 'hello' then says to catch up.
const listeners = new Set();
export const onLive = f => (listeners.add(f), () => listeners.delete(f));
const live = new EventSource('/api/events');
live.onmessage = e => { const m = JSON.parse(e.data); listeners.forEach(f => f(m)); };
live.addEventListener('hello', () => listeners.forEach(f => f({ type: 'hello' })));
