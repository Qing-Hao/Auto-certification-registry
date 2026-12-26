import { $, api, byAlphabet, data, daysLeft, esc, fmt, onLive, same } from './shared.js';

const SOON = 90, URGENT = 30;
let cat = 'All', view = 'cert', certs = [];
const days = n => `${n} ${n === 1 ? 'day' : 'days'}`;
const due = h => h.expires && daysLeft(h.expires) <= SOON;

export async function loadRegistry() {
  try { Object.assign(data, await api('registry')); } catch { return; }  // the next live message tries again
  const seen = new Map();
  for (const h of data.held) {
    const key = (h.certification + '|' + h.provider).toLowerCase(), known = data.known.find(k => same(k.name, h.certification));
    if (!seen.has(key)) seen.set(key, { name: h.certification, provider: h.provider, about: known?.about || 'No description yet.', held: [] });
    Object.assign(seen.get(key), { category: h.category }).held.push(h);
  }
  certs = [...seen.values()].sort((a, b) => byAlphabet(a.name, b.name));
  paint();
}

const dueRow = h => {
  const n = daysLeft(h.expires);
  return `<li><button data-c="${certs.findIndex(c => c.held.includes(h))}" class="${n <= URGENT ? 'u' : ''}"><span class="n">${n < 0 ? 'Expired' : n === 0 ? 'Today' : `${n} <small>${n === 1 ? 'day' : 'days'} left</small>`}</span><b>${esc(h.person)}</b><span>${esc(h.certification)}</span><span class="dt">${fmt(h.expires)}</span>${n < 0 ? `<span class="ag">${days(-n)} ago</span>` : `<span class="m"><i style="width:${Math.max(3, n / SOON * 100)}%"></i></span>`}</button></li>`;
};

function paint() {
  const list = data.held.filter(due).sort((a, b) => a.expires < b.expires ? -1 : 1), soon = list.filter(h => daysLeft(h.expires) >= 0), gone = list.filter(h => daysLeft(h.expires) < 0);
  $('soon').innerHTML = soon.map(dueRow).join('') || '<li>Nothing expires in the next 90 days.</li>';
  $('gone').innerHTML = gone.map(dueRow).join(''); $('eh').hidden = $('gone').hidden = !gone.length;
  $('nb').textContent = list.length; $('nb').hidden = !list.length; $('nb').setAttribute('aria-label', `${list.length} need recertifying`);
  $('people').innerHTML = [...new Set(data.held.map(h => h.person))].sort(byAlphabet).map(x => `<option value="${esc(x)}">`).join('');
  $('certn').innerHTML = [...new Set([...data.known.map(k => k.name), ...certs.map(c => c.name)])].sort(byAlphabet).map(x => `<option value="${esc(x)}">`).join('');
  const chosen = $('pv').value;
  $('pv').innerHTML = '<option value="">All providers</option>' + [...new Set(certs.map(c => c.provider))].sort(byAlphabet).map(p => `<option>${esc(p)}</option>`).join('');
  $('pv').value = chosen; if ($('pv').selectedIndex < 0) $('pv').value = '';
  $('empty').hidden = data.held.length > 0; $('full').hidden = !data.held.length;
  filter();
}

const certRow = c => { const n = c.held.filter(due).length; return `<button class="ct" data-c="${certs.indexOf(c)}"><b>${esc(c.name)}</b><span>${esc(c.provider)}</span><span class="h">${c.held.map(h => esc(h.person) + (h.proof ? '' : ' (no certificate yet)')).join(', ')}</span><span class="c">${c.held.length} ${c.held.length === 1 ? 'person' : 'people'}${n ? `<small>${n} to renew</small>` : ''}</span></button>`; };
const heldRow = h => { const n = h.expires ? daysLeft(h.expires) : null; return `<button class="ct" data-c="${certs.findIndex(c => c.held.includes(h))}"><b>${esc(h.certification)}</b><span>${esc(h.provider)}</span><span class="h">${h.proof ? 'Certificate on file' : 'No certificate yet'}</span><span class="c">${h.expires ? fmt(h.expires) : 'No expiry'}${n !== null && n <= SOON ? `<small>${n < 0 ? 'Expired' : days(n) + ' left'}</small>` : ''}</span></button>`; };
const group = (title, count, rows) => `<section class="grp"><div class="strip"><h2>${esc(title)}</h2><span>${count} ${count === 1 ? 'certification' : 'certifications'}</span></div><div>${rows}</div></section>`;

function filter() {
  const q = $('q').value.trim().toLowerCase(), p = $('pv').value, person = h => !q || h.person.toLowerCase().includes(q);
  const match = certs.filter(c => (!p || c.provider === p) && (!q || `${c.name} ${c.provider}`.toLowerCase().includes(q) || c.held.some(person)));
  const shown = match.filter(c => cat === 'All' || c.category === cat);
  $('tabs').innerHTML = ['All', ...data.categories].map(c => `<button data-t="${esc(c)}" aria-pressed="${c === cat}">${esc(c)} <span>${c === 'All' ? match.length : match.filter(x => x.category === c).length}</span></button>`).join('');
  for (const b of $('views').children) b.setAttribute('aria-pressed', b.dataset.v === view);
  let html;
  if (view === 'cert') html = data.categories.map(c => { const l = shown.filter(x => x.category === c); return l.length ? group(c, l.length, l.map(certRow).join('')) : ''; }).join('');
  else {
    const held = shown.flatMap(c => c.held.filter(h => person(h) || `${c.name} ${c.provider}`.toLowerCase().includes(q)));
    html = [...new Set(held.map(h => h.person))].sort(byAlphabet).map(who => { const l = held.filter(h => h.person === who); return group(who, l.length, l.map(heldRow).join('')); }).join('');
  }
  $('groups').innerHTML = html || '<p class="none">No certifications match. Try another category, provider or search.</p>';
}

function open(c) {
  $('dlg').innerHTML = `<div class="dh"><div><h2 id="dt">${esc(c.name)}</h2><p>${esc(c.provider)}, ${esc(c.category)}</p></div><button class="btn alt" data-x>Close</button></div><div class="db"><h3>What it’s for</h3><p>${esc(c.about)}</p><h3>Who has it</h3>${c.held.map(h => {
    const n = h.expires ? daysLeft(h.expires) : null, warn = n !== null && n <= SOON, cell = (t, d, k = '') => `<div style="display:block"><dt>${t}</dt><dd class="${k}">${d}</dd></div>`;
    return `<div class="hd"><div><b>${esc(h.person)}</b>${h.file ? `<a href="/api/files/${esc(h.file)}" target="_blank" rel="noopener">Open certificate</a>` : '<span class="tag no">No certificate yet</span>'}</div><dl>${cell('Issued', fmt(h.issued) || 'Not given')}${cell('Expires', (h.expires ? fmt(h.expires) : 'No expiry') + (warn ? `<br>${n < 0 ? 'Expired' : n === 0 ? 'Today' : days(n) + ' left'}` : ''), warn ? 'w1' : '')}${cell('Credential ID', esc(h.credential_id) || 'Not given')}</dl></div>`;
  }).join('')}</div>`;
  $('dlg').showModal(); $('dlg').scrollTop = 0;
}

export function startList() {
  $('list').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.c) open(certs[b.dataset.c]);
    if (b.dataset.v) { view = b.dataset.v; filter(); }
    if (b.dataset.t) { cat = b.dataset.t; filter(); [...$('tabs').children].find(x => x.dataset.t === cat).focus(); }
  });
  $('dlg').addEventListener('click', e => { if (e.target === $('dlg') || e.target.closest('[data-x]')) $('dlg').close(); });
  $('q').addEventListener('input', filter); $('pv').addEventListener('change', filter);
  onLive(m => { if (m.type === 'registry' || m.type === 'hello') loadRegistry(); });
}
