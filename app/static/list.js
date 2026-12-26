import { $, api, byAlphabet, data, daysLeft, esc, fmt, label, onLive } from './shared.js';

const SOON = 90, URGENT = 30, FEW = 4;
let cat = '', view = 'cert', certs = [];
const all = new Set();  // which of the lists at the top are shown in full
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`, days = n => plural(n, 'day', 'days');
const due = h => h.expires && daysLeft(h.expires) <= SOON;

export async function loadRegistry() {
  try { Object.assign(data, await api('registry')); } catch { return; }  // the next live message tries again
  const seen = new Map();
  for (const h of data.held) {
    const known = data.known.find(k => label(k.name) === label(h.certification));
    if (!seen.has(h.key)) seen.set(h.key, { key: h.key, name: h.certification, provider: h.provider, about: known?.about || 'No description yet.', held: [] });
    Object.assign(seen.get(h.key), { category: h.category }).held.push(h);
  }
  certs = [...seen.values()].sort((a, b) => byAlphabet(a.name, b.name) || byAlphabet(a.provider, b.provider));
  paint();
}

// What is wrong with the expiry date of an entry, in as few words as possible. Nothing when it is fine.
function problemWith(h, ago = 'Expired ') {
  if (!due(h)) return '';
  const n = daysLeft(h.expires), text = n < 0 ? `${ago}${days(-n)} ago` : n === 0 ? 'Expires today' : `${days(n)} left`;
  return `<span class="${n <= URGENT ? 'late' : 'soon'}">${text}</span>`;
}
// The name, with its provider when another one has a certification of the same name.
const title = h => esc(h.certification) + (certs.some(c => c.key !== h.key && label(c.name) === label(h.certification)) ? ` <small>${esc(h.provider)}</small>` : '');

// ---------- the answers at the top
function group(id, name, list) {  // the first few, then a button for the rest
  if (!list.length) return '';
  const rows = list.length <= FEW || all.has(id) ? list : list.slice(0, FEW - 1);
  return `${name ? `<h2>${name} <b>${list.length}</b></h2>` : ''}<ul>${rows.map(h => `<li><button data-h="${h.id}">${id === 'missing' ? '' : problemWith(h, '')}<b>${esc(h.person)}</b><span class="ti">${title(h)}</span>${id === 'missing' ? '' : `<time>${fmt(h.expires)}</time>`}</button></li>`).join('')}${rows.length < list.length || list.length > FEW ? `<li><button class="more" data-all="${id}" aria-expanded="${all.has(id)}">${all.has(id) ? 'Show fewer' : `Show all ${list.length}`}</button></li>` : ''}</ul>`;
}

function paint() {
  $('empty').hidden = data.held.length > 0; $('full').hidden = !data.held.length;
  const list = data.held.filter(due).sort((a, b) => a.expires < b.expires ? -1 : 1), late = list.filter(h => daysLeft(h.expires) < 0).reverse(), soon = list.filter(h => !late.includes(h)), missing = data.held.filter(h => !h.proof);
  $('say').textContent = list.length ? plural(list.length, 'certificate needs', 'certificates need') + ' renewing' : 'Nothing needs renewing';
  // With both kinds, each gets its own heading. One kind only needs this sentence.
  const both = late.length && soon.length;
  $('why').textContent = both ? '' : late.length ? `${late.length === 1 ? 'It has' : 'They have'} expired.` : `${!soon.length ? 'Nothing expires' : soon.length === 1 ? 'It expires' : 'They expire'} in the next ${SOON} days.`;
  $('due').innerHTML = group('late', both && 'Expired', late) + group('soon', both && `Expires in the next ${SOON} days`, soon);
  $('say2').textContent = plural(missing.length, 'certificate is', 'certificates are') + ' missing';
  $('missing').innerHTML = group('missing', '', missing); $('first').classList.toggle('two', missing.length > 0);
  $('nb').textContent = `${list.length} to renew`; $('nb').hidden = !list.length;
  const people = [...new Set(data.held.map(h => h.person))].sort(byAlphabet);
  $('sum').textContent = `${plural(people.length, 'person', 'people')}, ${plural(certs.length, 'certification', 'certifications')}`;
  $('people').innerHTML = people.map(x => `<option value="${esc(x)}">`).join('');
  $('certn').innerHTML = [...new Set([...data.known.map(k => k.name), ...certs.map(c => c.name)])].sort(byAlphabet).map(x => `<option value="${esc(x)}">`).join('');
  const used = data.categories.filter(c => certs.some(x => x.category === c));
  if (!used.includes(cat)) cat = '';
  $('cat').innerHTML = '<option value="">All categories</option>' + used.map(c => `<option value="${esc(c)}" ${c === cat ? 'selected' : ''}>${esc(c)} (${certs.filter(x => x.category === c).length})</option>`).join('');
  filter();
}

// ---------- what the team has: one line for each certification, or for each person
const item = (h, name) => [name, problemWith(h), !h.proof && '<small>No certificate yet</small>'].filter(Boolean).join('\u2002');  // only problems are marked
const certLine = c => `<li><button data-c="${esc(c.key)}"><b>${esc(c.name)}</b><span class="pr">${esc(c.provider)}</span><span class="num">${c.held.length}<i> ${c.held.length === 1 ? 'person' : 'people'}</i></span><span class="items">${c.held.map(h => `<span>${item(h, esc(h.person))}</span>`).join('')}</span></button></li>`;
const personLine = (who, held) => `<li><h3>${esc(who)}</h3><div class="items">${held.map(h => `<button data-h="${h.id}"><span>${item(h, title(h))}</span></button>`).join('')}</div></li>`;

function filter() {
  const q = $('q').value.trim().toLowerCase(), about = c => `${c.name} ${c.provider}`.toLowerCase().includes(q), person = h => h.person.toLowerCase().includes(q);
  const shown = certs.filter(c => (!cat || c.category === cat) && (about(c) || c.held.some(person)));
  for (const b of $('views').children) b.setAttribute('aria-pressed', b.dataset.v === view);
  $('groups').className = 'by' + view;
  if (!shown.length) return void ($('groups').innerHTML = '<p class="none">Nothing matches. Try another word or category.</p>');
  const held = Map.groupBy(shown.flatMap(c => c.held.filter(h => person(h) || about(c))), h => h.person);
  const [head, lines] = view === 'cert' ? [['Certification', 'Provider', 'People', 'Who has it'], shown.map(certLine)]
    : [['Person', 'Certifications'], [...held.keys()].sort(byAlphabet).map(who => personLine(who, held.get(who)))];
  $('groups').innerHTML = `<div class="cols" aria-hidden="true">${head.map(n => `<span>${n}</span>`).join('')}</div><ul>${lines.join('')}</ul>`;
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

let shown = null, first = null, note = '';  // the certification in the dialog, by key, the entry that was clicked, and what the last change did
function open(c, editing = null) {
  shown = c.key;
  const top = editing === 'cert'
    ? `<form class="ed" data-save="cert" novalidate><h2 id="dt">Edit for everyone who has it</h2><div class="grid"><div class="full">${field('ed-name', 'Certification name', c.name, 'text', 'list="certn" autocomplete="off"')}</div>${field('ed-provider', 'Provider', c.provider, 'text', 'autocomplete="off"')}<label class="f">Category<select id="ed-category">${data.categories.map(x => `<option ${x === c.category ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></div><p class="note look" id="ed-join" hidden></p>${problem}<div class="acts"><button class="btn" id="ed-save">Save</button><button type="button" class="btn alt" data-x="edit">Cancel</button></div></form>`
    : `<div><h2 id="dt" tabindex="-1">${esc(c.name)}</h2><p>${esc(c.provider)}, ${esc(c.category)}</p><button class="lk" data-edit="cert">Edit name, provider or category</button></div><button class="btn alt" data-x>Close</button>`;
  $('dlg').innerHTML = `<div class="dh ${editing === 'cert' ? 'one' : ''}">${top}</div><div class="db"><p class="said" role="status" ${note ? '' : 'hidden'}>${esc(note)}</p><h3>What it’s for</h3><p>${esc(c.about)}</p><h3>Who has it</h3>${[...c.held].sort((a, b) => (b.id === first) - (a.id === first)).map(h => entry(h, editing)).join('')}</div>`;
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
    const b = e.target.closest('button'), id = b?.dataset.all, h = data.held.find(x => x.id === +b?.dataset.h); if (!b) return;
    if (h || b.dataset.c) { first = h?.id; open(certs.find(c => c.key === (h?.key ?? b.dataset.c))); }
    if (b.dataset.v) { view = b.dataset.v; filter(); }
    if (id) { all.has(id) ? all.delete(id) : all.add(id); paint(); $('first').querySelector(`[data-all=${id}]`).focus(); }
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
  $('q').addEventListener('input', filter); $('cat').addEventListener('change', () => { cat = $('cat').value; filter(); });
  onLive(m => { if (m.type === 'registry' || m.type === 'hello') loadRegistry(); });
}
