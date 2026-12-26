import { $, api, byAlphabet, data, daysLeft, esc, fmt, label, onLive } from './shared.js';

const SOON = 90, URGENT = 30;
let cat = 'All', view = 'cert', certs = [];
const days = n => `${n} ${n === 1 ? 'day' : 'days'}`;
const due = h => h.expires && daysLeft(h.expires) <= SOON;

export async function loadRegistry() {
  try { Object.assign(data, await api('registry')); } catch { return; }  // the next live message tries again
  const seen = new Map();
  for (const h of data.held) {
    const known = data.known.find(k => label(k.name) === label(h.certification));
    if (!seen.has(h.key)) seen.set(h.key, { key: h.key, name: h.certification, provider: h.provider, about: known?.about || 'No description yet.', held: [] });
    Object.assign(seen.get(h.key), { category: h.category }).held.push(h);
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

// ---------- the details of one certification, and editing them
const problem = '<div role="alert"><p class="e" id="ed-e"></p></div>';
const field = (id, name, value, type = 'text', more = '') => `<label class="f">${name}<input id="${id}" type="${type}" value="${esc(value)}" ${more}></label>`;

function entry(h, editing) {
  if (editing === h.id) return `<form class="hd ed" data-save="entry" data-id="${h.id}" novalidate><div class="grid"><div class="full">${field('ed-person', 'Person', h.person, 'text', 'list="people" autocomplete="off"')}</div>${field('ed-issued', 'Issue date (optional)', h.issued, 'date')}<div>${field('ed-expires', 'Expiry date', h.expires, 'date', h.expires ? '' : 'disabled')}<label class="tick"><input type="checkbox" id="ed-never" ${h.expires ? '' : 'checked'}>No expiry</label></div><div class="full">${field('ed-id', 'Credential ID (optional)', h.credential_id, 'text', 'autocomplete="off"')}</div></div>${problem}<div class="acts"><button class="btn">Save</button><button type="button" class="btn alt" data-x="edit">Cancel</button></div></form>`;
  const n = h.expires ? daysLeft(h.expires) : null, warn = n !== null && n <= SOON, cell = (t, d, k = '') => `<div style="display:block"><dt>${t}</dt><dd class="${k}">${d}</dd></div>`;
  return `<div class="hd"><div><b>${esc(h.person)}</b>${h.file ? `<a href="/api/files/${esc(h.file)}" target="_blank" rel="noopener">Open certificate</a>` : '<span class="tag no">No certificate yet</span>'}</div><dl>${cell('Issued', fmt(h.issued) || 'Not given')}${cell('Expires', (h.expires ? fmt(h.expires) : 'No expiry') + (warn ? `<br>${n < 0 ? 'Expired' : n === 0 ? 'Today' : days(n) + ' left'}` : ''), warn ? 'w1' : '')}${cell('Credential ID', esc(h.credential_id) || 'Not given')}</dl>${editing === 'remove' + h.id
    ? `<div class="ask" role="alert"><p>Remove this entry${h.file ? ' and its stored certificate' : ''}? This can’t be undone.</p>${problem}<div class="acts"><button class="btn" data-remove="${h.id}">Remove</button><button class="btn alt" data-x="edit">Keep it</button></div></div>`
    : `<p class="lks"><button class="lk" data-edit="${h.id}" aria-label="Edit ${esc(h.person)}">Edit</button><button class="lk" data-edit="remove${h.id}" aria-label="Remove ${esc(h.person)}">Remove</button></p>`}</div>`;
}

let shown = null, note = '';  // the certification in the dialog, by key, and what the last change did
function open(c, editing = null) {
  shown = c.key;
  const top = editing === 'cert'
    ? `<form class="ed" data-save="cert" novalidate><h2 id="dt">Edit for everyone who has it</h2><div class="grid"><div class="full">${field('ed-name', 'Certification name', c.name, 'text', 'list="certn" autocomplete="off"')}</div>${field('ed-provider', 'Provider', c.provider, 'text', 'autocomplete="off"')}<label class="f">Category<select id="ed-category">${data.categories.map(x => `<option ${x === c.category ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></div><p class="note look" id="ed-join" hidden></p>${problem}<div class="acts"><button class="btn" id="ed-save">Save</button><button type="button" class="btn alt" data-x="edit">Cancel</button></div></form>`
    : `<div><h2 id="dt" tabindex="-1">${esc(c.name)}</h2><p>${esc(c.provider)}, ${esc(c.category)}</p><button class="lk" data-edit="cert">Edit name, provider or category</button></div><button class="btn alt" data-x>Close</button>`;
  $('dlg').innerHTML = `<div class="dh ${editing === 'cert' ? 'one' : ''}">${top}</div><div class="db"><p class="said" role="status" ${note ? '' : 'hidden'}>${esc(note)}</p><h3>What it’s for</h3><p>${esc(c.about)}</p><h3>Who has it</h3>${c.held.map(h => entry(h, editing)).join('')}</div>`;
  note = '';
  if (!$('dlg').open) { $('dlg').showModal(); $('dlg').scrollTop = 0; }
  $('dlg').querySelector('form input, .ask .btn.alt')?.focus();
}

const keyOf = (name, provider) => `${label(name)}|${label(provider)}`;
function sayJoin() {  // before a rename makes two certifications one
  const c = certs.find(x => x.key === shown), other = certs.find(x => x.key === keyOf($('ed-name').value, $('ed-provider').value) && x !== c);
  $('ed-join').hidden = !other; $('ed-save').textContent = other ? 'Join them' : 'Save';
  if (other) $('ed-join').textContent = `This is already listed, with ${other.held.length} ${other.held.length === 1 ? 'person' : 'people'}. The two become one. Anyone in both keeps only the certificate that expires last.`;
}

async function save(form) {
  const c = certs.find(x => x.key === shown), put = (path, body) => api(path, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  let next = shown, call;
  if (form.dataset.save === 'cert') {
    const name = $('ed-name').value, provider = $('ed-provider').value;
    if (!name.trim() || !provider.trim()) return void ($('ed-e').textContent = 'Enter the name and the provider.');
    next = keyOf(name, provider);
    call = () => put('certifications?key=' + encodeURIComponent(c.key), { certification: name, provider, category: $('ed-category').value });
  } else {
    const person = $('ed-person').value, issued = $('ed-issued').value, expires = $('ed-never').checked ? null : $('ed-expires').value;
    const wrong = !person.trim() ? 'Enter the person’s name.' : expires === '' ? 'Enter an expiry date or tick “No expiry”.' : expires && issued && expires < issued ? 'Expiry can’t be before the issue date.' : '';
    if (wrong) return void ($('ed-e').textContent = wrong);
    call = () => put('held/' + form.dataset.id, { person, issued: issued || null, expires, credential_id: $('ed-id').value.trim() || null });
  }
  await change(call, next, r => r.joined ? `Saved. ${r.joined} ${r.joined === 1 ? 'duplicate was' : 'duplicates were'} joined.` : 'Saved.');
}

async function change(call, next, say) {
  try { note = say(await call()); } catch (e) { note = ''; if ($('ed-e')) $('ed-e').textContent = e.message; return; }
  await loadRegistry();
  const c = certs.find(x => x.key === next);
  c ? open(c) : $('dlg').close();
}

export function startList() {
  $('list').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.c) open(certs[b.dataset.c]);
    if (b.dataset.v) { view = b.dataset.v; filter(); }
    if (b.dataset.t) { cat = b.dataset.t; filter(); [...$('tabs').children].find(x => x.dataset.t === cat).focus(); }
  });
  $('dlg').addEventListener('click', e => {
    const b = e.target.closest('button'), c = certs.find(x => x.key === shown);
    if (e.target === $('dlg') ? !$('dlg').querySelector('form') : b?.dataset.x === '') return $('dlg').close();
    if (!b) return;
    if (b.dataset.remove) return change(() => api('held/' + b.dataset.remove, { method: 'DELETE' }), shown, () => 'Removed.');
    if (!c) return b.dataset.x || b.dataset.edit ? $('dlg').close() : undefined;  // someone else removed or renamed it
    if (b.dataset.x === 'edit') open(c);
    if (b.dataset.edit) open(c, /^\d+$/.test(b.dataset.edit) ? +b.dataset.edit : b.dataset.edit);
  });
  $('dlg').addEventListener('submit', e => { e.preventDefault(); save(e.target); });
  $('dlg').addEventListener('input', e => {
    if (e.target.id === 'ed-never') { $('ed-expires').disabled = e.target.checked; if (e.target.checked) $('ed-expires').value = ''; }
    if (['ed-name', 'ed-provider'].includes(e.target.id)) sayJoin();
  });
  $('q').addEventListener('input', filter); $('pv').addEventListener('change', filter);
  onLive(m => { if (m.type === 'registry' || m.type === 'hello') loadRegistry(); });
}
