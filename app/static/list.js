import { $, api, byAlphabet, data, daysLeft, esc, fmt, label, onLive } from './shared.js';

// The page keeps its size however long the list gets: a few rows at the top, a page of lines below, a few names on a line.
const SOON = 90, URGENT = 30, FEW = 4, PAGE = 15, NAMES = 6;
let cat = '', view = 'cert', certs = [], lines = PAGE;
const wide = new Set();  // people and providers whose certifications are all shown
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`, days = n => plural(n, 'day', 'days');
const due = h => h.expires && daysLeft(h.expires) <= SOON;
const toRenew = () => data.held.filter(due).sort((a, b) => a.expires < b.expires ? -1 : 1);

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
const dueRow = h => `<li><button data-h="${h.id}">${problemWith(h, '')}<b>${esc(h.person)}</b><span class="ti">${title(h)}</span><time>${fmt(h.expires)}</time></button></li>`;
const missingRow = h => `<li><button data-h="${h.id}"><b>${esc(h.person)}</b><span class="ti">${title(h)}</span></button></li>`;
function group(to, name, list, row) {  // the first few, then a button that opens the whole list in the panel
  if (!list.length) return '';
  const few = list.length <= FEW ? list : list.slice(0, FEW - 1);
  return `${name ? `<h2>${name} <b>${list.length}</b></h2>` : ''}<ul>${few.map(row).join('')}${few.length < list.length ? `<li><button class="more" data-to="${to}">See all ${list.length}</button></li>` : ''}</ul>`;
}

function paint() {
  $('empty').hidden = data.held.length > 0; $('full').hidden = !data.held.length;
  const list = toRenew(), late = list.filter(h => daysLeft(h.expires) < 0).reverse(), soon = list.filter(h => !late.includes(h)), missing = data.held.filter(h => !h.proof);
  $('say').textContent = list.length ? plural(list.length, 'certificate needs', 'certificates need') + ' renewing' : 'Nothing needs renewing';
  // With both kinds, each gets its own heading. One kind only needs this sentence.
  const both = late.length && soon.length;
  $('why').textContent = both ? '' : late.length ? `${late.length === 1 ? 'It has' : 'They have'} expired.` : `${!soon.length ? 'Nothing expires' : soon.length === 1 ? 'It expires' : 'They expire'} in the next ${SOON} days.`;
  $('due').innerHTML = group('late', both && 'Expired', late, dueRow) + group('soon', both && `Expires in the next ${SOON} days`, soon, dueRow);
  $('say2').textContent = plural(missing.length, 'certificate is', 'certificates are') + ' missing';
  $('missing').innerHTML = group('missing', '', missing, missingRow); $('first').classList.toggle('two', missing.length > 0);
  $('nb').textContent = `${list.length} to renew`; $('nb').hidden = !list.length;
  const people = [...new Set(data.held.map(h => h.person))].sort(byAlphabet);
  $('sum').textContent = `${plural(people.length, 'person', 'people')}, ${plural(certs.length, 'certification', 'certifications')}`;
  $('people').innerHTML = people.map(x => `<option value="${esc(x)}">`).join('');
  $('certn').innerHTML = [...new Set([...data.known.map(k => k.name), ...certs.map(c => c.name)])].sort(byAlphabet).map(x => `<option value="${esc(x)}">`).join('');
  const used = data.categories.filter(c => certs.some(x => x.category === c));
  if (!used.includes(cat)) cat = '';
  if (listed && $('dlg').querySelector('[data-list]')) drawAll();
  $('cat').innerHTML = '<option value="">All categories</option>' + used.map(c => `<option value="${esc(c)}" ${c === cat ? 'selected' : ''}>${esc(c)} (${certs.filter(x => x.category === c).length})</option>`).join('');
  filter();
}

// ---------- what the team has: one line for each certification, person or provider
const item = (h, name) => [name, problemWith(h), !h.proof && '<small>No certificate yet</small>'].filter(Boolean).join('\u2002');  // only problems are marked
// When not everything fits on a line, what needs attention goes first. The panels behind See all have all of it.
const worst = h => due(h) ? daysLeft(h.expires) : h.proof ? Infinity : SOON + 1;
const fit = (held, all) => all || held.length <= NAMES ? held : [...held].sort((a, b) => worst(a) - worst(b) || 0).slice(0, NAMES - 1);
const certLine = c => { const few = fit(c.held); return `<li><button data-c="${esc(c.key)}"><b>${esc(c.name)}</b><span class="pr">${esc(c.provider)}</span><span class="num">${c.held.length}<i> ${c.held.length === 1 ? 'person' : 'people'}</i></span><span class="items">${few.map(h => `<span>${item(h, esc(h.person))}</span>`).join('')}${few.length < c.held.length ? `<span class="rest">and ${c.held.length - few.length} more</span>` : ''}</span></button></li>`; };
const personLine = (who, held) => { const few = fit(held, wide.has(who)); return `<li><h3>${esc(who)}</h3><div class="items">${few.map(h => `<button data-h="${h.id}"><span>${item(h, title(h))}</span></button>`).join('')}${held.length > NAMES ? `<button data-wide="${esc(who)}" aria-expanded="${wide.has(who)}"><span class="rest">${wide.has(who) ? 'Show fewer' : `and ${held.length - few.length} more`}</span></button>` : ''}</div></li>`; };
// A provider's line: its certifications, each with how many people have it and how many of those need renewing.
const providerLine = (key, list) => {
  const renew = c => c.held.filter(due).length, few = wide.has(key) || list.length <= NAMES ? list : [...list].sort((a, b) => renew(b) - renew(a)).slice(0, NAMES - 1);
  return `<li><h3>${esc(list[0].provider)}</h3><div class="items">${few.map(c => `<button data-c="${esc(c.key)}"><span>${esc(c.name)}\u2002<small>${plural(c.held.length, 'person', 'people')}</small>${renew(c) ? `\u2002<span class="late">${renew(c)} to renew</span>` : ''}</span></button>`).join('')}${list.length > NAMES ? `<button data-wide="${esc(key)}" aria-expanded="${wide.has(key)}"><span class="rest">${wide.has(key) ? 'Show fewer' : `and ${list.length - few.length} more`}</span></button>` : ''}</div></li>`;
};

function filter() {
  const q = $('q').value.trim().toLowerCase(), about = c => `${c.name} ${c.provider}`.toLowerCase().includes(q), person = h => h.person.toLowerCase().includes(q);
  const shown = certs.filter(c => (!cat || c.category === cat) && (about(c) || c.held.some(person))), held = shown.flatMap(c => c.held.filter(h => person(h) || about(c)));
  for (const b of $('views').children) b.setAttribute('aria-pressed', b.dataset.v === view);
  let head = [], all, html;
  if (view === 'cert') { head = ['Certification', 'Provider', 'People', 'Who has it']; all = shown; html = l => `<ul>${l.map(certLine).join('')}</ul>`; }
  else if (view === 'provider') {
    const providers = Map.groupBy(shown, c => 'by ' + label(c.provider));
    head = ['Provider', 'Certifications']; all = [...providers].sort(([, a], [, b]) => byAlphabet(a[0].provider, b[0].provider)); html = l => `<ul>${l.map(([key, list]) => providerLine(key, list)).join('')}</ul>`;
  } else {
    const people = Map.groupBy(held, h => h.person);
    head = ['Person', 'Certifications']; all = [...people.keys()].sort(byAlphabet); html = l => `<ul>${l.map(who => personLine(who, people.get(who))).join('')}</ul>`;
  }
  $('groups').className = view === 'cert' ? 'bycert' : 'bywho';
  if (!all.length) return void ($('groups').innerHTML = '<p class="none">Nothing matches. Try another word or category.</p>');
  const left = all.length - lines;
  $('groups').innerHTML = `${head.length ? `<div class="cols" aria-hidden="true">${head.map(n => `<span>${n}</span>`).join('')}</div>` : ''}${html(all.slice(0, lines))}${left > 0 ? `<p class="paged"><span>${lines} of ${all.length} shown</span><button class="more" id="next">Show ${Math.min(PAGE, left)} more</button></p>` : ''}`;
}
const restart = () => { lines = PAGE; filter(); };  // a new question starts at the top again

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

// ---------- See all: the whole list in the panel, so that the page behind it stays as it was
let listed = null;  // what the panel lists, and how far it was scrolled when an entry was opened from it
const monthOf = h => new Date(h.expires + 'T00:00').toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
function drawAll() {
  const at = $('dlg').scrollTop, had = $('dlg').contains(document.activeElement) && document.activeElement.dataset;
  const all = toRenew(), late = all.filter(h => daysLeft(h.expires) < 0).reverse(), soon = all.filter(h => daysLeft(h.expires) >= 0), months = Map.groupBy(soon, monthOf);
  const missing = data.held.filter(h => !h.proof).sort((a, b) => byAlphabet(a.person, b.person)), lost = listed.kind === 'missing';
  const picks = lost ? [] : [['late', 'Expired', late], ['soon', `Next ${SOON} days`, soon], ...(months.size > 1 ? [...months].map(([m, l]) => [m, m.slice(0, 3), l]) : [])].filter(([, , l]) => l.length);
  if (!lost && !picks.some(([id]) => id === listed.kind)) listed.kind = picks[0]?.[0] ?? 'soon';
  const now = lost ? missing : picks.find(([id]) => id === listed.kind)?.[2] ?? [], rows = l => `<ul>${l.map(lost ? missingRow : dueRow).join('')}</ul>`;
  $('dlg').innerHTML = `<div class="dh" data-list><div><h2 id="dt" tabindex="-1">${lost ? plural(missing.length, 'certificate is', 'certificates are') + ' missing' : plural(all.length, 'certificate needs', 'certificates need') + ' renewing'}</h2>${lost ? '<p>Listed from a resume. Drop in the certificate itself.</p>' : ''}</div><button class="btn alt" data-x>Close</button>${picks.length > 1 ? `<div class="picks" role="group" aria-label="Show">${picks.map(([id, n, l]) => `<button data-pick="${id}" aria-pressed="${id === listed.kind}">${n} <i>${l.length}</i></button>`).join('')}</div>` : ''}</div><div class="all">${!now.length ? '<p class="none">Nothing left here.</p>' : listed.kind === 'soon' && months.size > 1 ? [...months].map(([m, l]) => `<h3>${m} <b>${l.length}</b></h3>${rows(l)}`).join('') : rows(now)}</div>`;
  $('dlg').scrollTop = at;
  if (had) ($('dlg').querySelector(had.pick ? `[data-pick="${had.pick}"]` : had.h ? `[data-h="${had.h}"]` : 'x-none') ?? $('dt')).focus({ preventScroll: true });
}
function seeAll(kind) { listed = { kind, at: 0 }; drawAll(); $('dlg').showModal(); $('dlg').scrollTop = 0; $('dt').focus(); }
function back() { const { at } = listed, id = first; drawAll(); $('dlg').scrollTop = at; ($('dlg').querySelector(`[data-h="${id}"]`) ?? $('dt')).focus({ preventScroll: true }); }

let shown = null, first = null, note = '';  // the certification in the dialog, by key, the entry that was clicked, and what the last change did
function open(c, editing = null) {
  shown = c.key;
  const top = editing === 'cert'
    ? `<form class="ed" data-save="cert" novalidate><h2 id="dt">Edit for everyone who has it</h2><div class="grid"><div class="full">${field('ed-name', 'Certification name', c.name, 'text', 'list="certn" autocomplete="off"')}</div>${field('ed-provider', 'Provider', c.provider, 'text', 'autocomplete="off"')}<label class="f">Category<select id="ed-category">${data.categories.map(x => `<option ${x === c.category ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></div><p class="note look" id="ed-join" hidden></p>${problem}<div class="acts"><button class="btn" id="ed-save">Save</button><button type="button" class="btn alt" data-x="edit">Cancel</button></div></form>`
    : `<div>${listed ? '<button class="lk back" data-back>Back to the list</button>' : ''}<h2 id="dt" tabindex="-1">${esc(c.name)}</h2><p>${esc(c.provider)}, ${esc(c.category)}</p><button class="lk" data-edit="cert">Edit name, provider or category</button></div><button class="btn alt" data-x>Close</button>`;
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
  c ? open(c) : listed ? back() : $('dlg').close();
}

export function startList() {
  $('list').addEventListener('click', e => {
    const b = e.target.closest('button'), h = data.held.find(x => x.id === +b?.dataset.h); if (!b) return;
    if (h || b.dataset.c) { first = h?.id; open(certs.find(c => c.key === (h?.key ?? b.dataset.c))); }
    if (b.dataset.v) { view = b.dataset.v; restart(); }
    if (b.dataset.to) seeAll(b.dataset.to);
    if (b.id === 'next') { const from = lines; lines += PAGE; filter(); $('groups').querySelectorAll('ul > li')[from]?.querySelector('button').focus(); }
    if (b.dataset.wide) { const w = b.dataset.wide; wide.has(w) ? wide.delete(w) : wide.add(w); filter(); [...$('groups').querySelectorAll('[data-wide]')].find(x => x.dataset.wide === w)?.focus(); }
  });
  $('dlg').addEventListener('click', e => {
    const b = e.target.closest('button'), c = certs.find(x => x.key === shown);
    if (e.target === $('dlg') ? !$('dlg').querySelector('form') : b?.dataset.x === '') return $('dlg').close();
    if (!b) return;
    if (b.dataset.pick) { listed.kind = b.dataset.pick; drawAll(); return void ($('dlg').scrollTop = 0); }
    if ('back' in b.dataset) return back();
    if (b.dataset.h) {
      const h = data.held.find(x => x.id === +b.dataset.h); if (!h) return;
      listed.at = $('dlg').scrollTop; first = h.id; open(certs.find(x => x.key === h.key)); $('dlg').scrollTop = 0; return $('dt').focus();
    }
    if (b.dataset.remove) return change(() => api('held/' + b.dataset.remove, { method: 'DELETE' }), shown, () => 'Removed.');
    if (!c) return b.dataset.x || b.dataset.edit ? $('dlg').close() : undefined;  // someone else removed or renamed it
    if (b.dataset.x === 'edit') open(c);
    if (b.dataset.edit) open(c, /^\d+$/.test(b.dataset.edit) ? +b.dataset.edit : b.dataset.edit);
  });
  $('dlg').addEventListener('close', () => { listed = null; });
  $('dlg').addEventListener('submit', e => { e.preventDefault(); save(e.target); });
  $('dlg').addEventListener('input', e => {
    if (e.target.id === 'ed-never') { $('ed-expires').disabled = e.target.checked; if (e.target.checked) $('ed-expires').value = ''; }
    if (['ed-name', 'ed-provider'].includes(e.target.id)) sayJoin();
  });
  $('q').addEventListener('input', restart); $('cat').addEventListener('change', () => { cat = $('cat').value; restart(); });
  onLive(m => { if (m.type === 'registry' || m.type === 'hello') loadRegistry(); });
}
