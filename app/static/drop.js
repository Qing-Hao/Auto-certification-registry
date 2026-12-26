import { $, api, data, esc, fmt, label, onLive } from './shared.js';
import { gridScan, wait } from './scan.js';

const ROUTES = {
  gates: ['Jev + LLM', 'Free OCR, then Jev. The LLM only sees pages Jev is unsure about.'],
  llm: ['LLM only', 'The LLM looks at the page picture and does everything.'],
  both: ['Compare both', 'Reads the file both ways and shows the differences and times.']
};
const STEPS = { ocr: 'Turning the page into text', jev: 'Jev is picking the details', llm: 'Asking the LLM about what’s unclear', logo: 'Looking for a provider logo', llm_only: 'The LLM is reading the page' };
const PARTS = { ocr: 'OCR', jev: 'Jev', llm: 'LLM', logo: 'Logo check' };
const FIELDS = [['certification', 'Certification'], ['provider', 'Provider'], ['issued', 'Issue date'], ['expires', 'Expiry date'], ['credential_id', 'Credential ID']];
const stage = $('stage'), secs = s => s < 0.095 ? s.toFixed(2) + ' s' : s.toFixed(1) + ' s';
let missing = {}, chosen = 'gates', run = 0, cur = null, queue = [], total = 0, skipped = [], stopLive = null;

const show = html => { stage.innerHTML = html; scrollTo(0, 0); stage.querySelector('[tabindex="-1"]')?.focus({ preventScroll: true }); };
const count = () => total > 1 ? `<p class="cnt">File ${total - queue.length} of ${total}</p>` : '';
const okType = n => /\.(pdf|png|jpe?g)$/i.test(n);
const value = (k, v) => k === 'issued' || k === 'expires' ? fmt(v) : v || '';
const timeStrip = t => `<dl class="time"><div class="tot"><dt>Processing time</dt><dd>${secs(t.total)}</dd></div>${Object.entries(PARTS).filter(([k]) => k in t).map(([k, n]) => `<div><dt>${n}</dt><dd>${secs(t[k])}</dd></div>`).join('')}</dl>`;

// ---------- the drop page
export async function startDrop() {
  try { chosen = localStorage.getItem('route') || chosen; } catch { /* private window */ }
  let error = '';
  try { missing = await api('config'); } catch (e) { error = e.message; }
  if (!ROUTES[chosen] || missing[chosen]?.length) chosen = Object.keys(ROUTES).find(r => !missing[r]?.length) || 'gates';
  idle(error);
}
export function leaveDone() { if (stage.querySelector('.done')) next(); }

function idle(error = '') {
  leave(); queue = []; total = 0;
  show(`<div class="idle"><div class="intro"><h1 tabindex="-1">Drop your certificates here</h1><p class="lead">Add a certificate, or a resume that lists several. You check what was read before it joins the team list.</p><div role="alert">${error ? `<p class="err">${esc(error)}</p>` : ''}</div>
  <fieldset class="with"><legend>Read with</legend>${Object.entries(ROUTES).map(([k, [name, about]]) => { const no = missing[k] || []; return `<label><input type="radio" name="route" value="${k}" ${k === chosen ? 'checked' : ''} ${no.length ? 'disabled' : ''}><b>${name}</b><span>${no.length ? `Needs the ${esc(no.join(' and '))} key in the .env file.` : about}</span></label>`; }).join('')}</fieldset>
  <dl class="spec"><div><dt>Accepts</dt><dd>PDF, PNG, JPEG, up to 20 MB</dd></div><div><dt>Must show</dt><dd>Name, certification, provider</dd></div><div><dt>Also reads</dt><dd>Credential ID, issue date, expiry date</dd></div><div><dt>Stored as</dt><dd>PDF</dd></div></dl></div>
  <div class="dropc"><input type="file" id="file" multiple accept=".pdf,.png,.jpg,.jpeg"><label class="zone" for="file" id="zone"><i class="fr"></i><b>Drop files or choose from your device</b><span>One file or several at once</span><span class="btn">Choose files</span></label></div></div>`);
}
function take(files) {
  files = [...files]; if (!files.length) return;
  const good = files.filter(f => okType(f.name)), bad = files.filter(f => !okType(f.name)).map(f => f.name);
  if (!good.length) return idle(`${bad.join(', ')} can’t be added. Only PDF, PNG and JPEG files are accepted.`);
  if (missing[chosen]?.length) return idle(`The ${missing[chosen].join(' and ')} key is missing. Add it to the .env file and restart the server.`);
  queue = good; total = good.length; skipped = bad; next();
}
function leave() {  // forget the current file, here and on the server
  run++; stopLive?.(); stopLive = null; clearInterval(cur?.tick);
  if (cur?.id && !cur.saved) fetch('/api/jobs/' + cur.id, { method: 'DELETE' }).catch(() => {});
  cur = null;
}
function next() { leave(); queue.length ? read(queue.shift()) : idle(); }

// ---------- sending and reading
async function read(file) {
  const me = ++run, live = () => me === run, s = cur = { file, name: file.name, pdf: file.name.replace(/\.[^.]+$/, '.pdf') }, ext = file.name.split('.').pop().toUpperCase();
  show(`<div class="send">${count()}<h1 tabindex="-1" id="sh">Sending your file</h1><div class="chute"><div class="sheet" id="sheet"><em id="ext">${esc(ext)}</em><small>${esc(s.name)}</small></div></div><div class="bar"><i id="bi"></i></div><p role="status">Uploading ${esc(s.name)}</p>${skipped.length ? `<p class="err">Skipped ${esc(skipped.join(', '))}. Only PDF, PNG and JPEG files are accepted.</p>` : ''}<button class="btn alt" data-a="cancel">Cancel</button></div>`);
  skipped = []; $('bi').style.width = '45%';
  const messages = []; let notify = () => {};
  stopLive = onLive(m => { if (m.job === s.id || m.type === 'hello') { messages.push(m); notify(); } });
  try {
    const body = new FormData(); body.append('file', file);
    const [sent] = await Promise.all([api('files?route=' + chosen, { method: 'POST', body }), wait(600)]);
    if (!live()) return void fetch('/api/jobs/' + sent.id, { method: 'DELETE' });
    s.id = sent.id;
  } catch (e) { if (live()) { queue.length ? failed(e.message) : idle(e.message); } return; }
  if (ext !== 'PDF') { $('sheet').classList.add('pdf'); $('ext').textContent = 'PDF'; $('sheet').querySelector('small').textContent = s.pdf; await wait(350); if (!live()) return; }
  $('sheet').classList.add('go'); $('bi').style.width = '100%'; await wait(650); if (!live()) return;

  const picture = n => `/api/jobs/${s.id}/pages/${n}?t=${Date.now()}`, started = performance.now();
  show(`${count()}<div class="read"><div class="plate"><div class="paper"><img id="pic" src="${picture(0)}" alt="Your file"></div><p class="pgn" id="pgn"></p></div><div><div class="strip"><h2 tabindex="-1" id="rh">Reading your file</h2><span>${esc(s.pdf)}</span></div><dl class="time" id="tm"><div class="tot"><dt>Reading for</dt><dd id="tick">0.0 s</dd></div><div><dt>Now</dt><dd id="now" style="font:500 15px var(--mono);color:inherit" role="status">Waiting for its turn</dd></div></dl><ul class="found" id="fd">${[['', 'Name'], ...FIELDS].map(f => `<li class="wait"><span>${f[1]}</span><b>Looking…</b></li>`).join('')}</ul><div id="after" role="alert"></div><div class="acts" id="ca"><button class="btn alt" data-a="cancel">Cancel</button></div></div></div>`);
  s.tick = setInterval(() => { if ($('tick')) $('tick').textContent = secs((performance.now() - started) / 1000); }, 100);
  const paper = stage.querySelector('.paper'); await $('pic').decode().catch(() => {}); if (!live()) return;
  let scan = gridScan(paper), shown = 0;

  // Live messages say when to look again. The slow check every few seconds is for a lost connection.
  let job;
  while (true) {
    try { job = await api('jobs/' + s.id); } catch (e) { if (live()) failed(e.message); return; }
    if (!live()) return;
    if (job.step) $('now').textContent = (job.route === 'both' ? (job.results.gates ? 'Second way: ' : 'First way: ') : '') + (STEPS[job.step] || '');
    if (job.status === 'done' || job.status === 'error') break;
    if (!messages.length) await Promise.race([new Promise(r => { notify = r; }), wait(4000)]);
    messages.length = 0; if (!live()) return;
  }
  clearInterval(s.tick); stopLive?.(); stopLive = null; scan.stopWave();
  if (job.status === 'error') { $('rh').textContent = 'This file couldn’t be read'; return stop('This file couldn’t be read', job.error, true); }

  s.results = job.results; s.pages = job.pages;
  const r = s.result = job.results.gates || job.results.llm, label = job.route === 'both' ? 'Jev + LLM' : '';
  $('tm').outerHTML = timeStrip(r.times); $('rh').textContent = 'Finished reading';
  if (label) stage.querySelector('.strip span').textContent = label;
  if (job.pages[0]) { $('pic').src = picture(0); await $('pic').decode().catch(() => {}); scan.end(); scan = gridScan(paper); scan.stopWave(); }
  const many = r.items.length > 1 || r.kind === 'resume';
  const rows = [['name', 'Name', r.name, 1], ...(many ? r.items.map((i, n) => ['certification', `Certification ${n + 1}`, i.certification, n + 1]) : FIELDS.map(([k, l]) => [k, l, value(k, r.items[0]?.[k]), 1]))];
  $('fd').innerHTML = rows.map(x => `<li class="wait"><span>${x[1]}</span><b>…</b></li>`).join('');
  for (const [n, [k, , v, item]] of rows.entries()) {
    const at = r.boxes.find(b => (b.field === k && b.item === item) || (r.kind === 'resume' && b.field === `${k} ${item}`));
    if (at && v) {
      if (at.page !== shown) { paper.querySelectorAll('.lock').forEach(x => x.remove()); $('pic').src = picture(at.page); await $('pic').decode().catch(() => {}); if (!live()) return; paper.querySelector('.scan').remove(); scan = gridScan(paper); scan.stopWave(); shown = at.page; }
      if (job.pages.length > 1) $('pgn').textContent = `Page ${at.page + 1} of ${job.pages.length}`;
      await scan.lock(at.box);
    }
    if (!live()) return;
    const li = $('fd').children[n]; li.className = v ? 'in' : 'no'; li.lastChild.textContent = v || 'Not found';
    await wait(at ? 220 : 90); if (!live()) return;
  }
  scan.end(); await wait(500); if (!live()) return;
  if (job.route === 'both') return compare();
  r.outcome === 'block' ? blocked(r) : check(r);
}

function stop(title, text, retry) {
  $('ca')?.remove(); $('fd')?.remove(); $('tm')?.remove(); stage.querySelector('.scan')?.classList.add('off');
  $('after').innerHTML = `<div class="block"><h2>${esc(title)}</h2><p>${esc(text)}</p><div class="acts">${retry ? '<button class="btn" data-a="again">Try again</button>' : ''}<button class="btn alt" data-a="next">${queue.length ? 'Go to the next file' : 'Drop another file'}</button></div></div>`;
}
function failed(text) {
  clearInterval(cur?.tick);
  if ($('after')) return stop('This file couldn’t be read', text, true);
  show(`${count()}<div class="block"><h2 tabindex="-1">This file couldn’t be sent</h2><p>${esc(text)}</p><div class="acts"><button class="btn" data-a="again">Try again</button><button class="btn alt" data-a="next">Go to the next file</button></div></div>`);
}
function blocked(r) {
  const why = r.reason ? r.reason[0].toUpperCase() + r.reason.slice(1) + (/[.!?]$/.test(r.reason) ? '' : '.') : '';
  $('ca').remove();
  $('after').innerHTML = `<div class="block"><h2>This file was blocked</h2><p>${esc(why || 'It doesn’t look like a certification.')} Nothing was added to the list.</p><div class="acts"><button class="btn" data-a="next">${queue.length ? 'Go to the next file' : 'Try another file'}</button><button class="btn alt" data-a="appeal">This is a certificate</button></div></div>`;
  $('after').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

// ---------- comparing both ways
const OUTCOME = { read: 'Read', help: 'Needs a person', block: 'Blocked' };
function compare() {
  const { gates: a, llm: b } = cur.results, rows = [['Result', OUTCOME[a.outcome], OUTCOME[b.outcome]], ['Processing time', secs(a.times.total), secs(b.times.total), 1], ['Reason', a.reason, b.reason, 1], ['Name', a.name, b.name]], many = Math.max(a.items.length, b.items.length) > 1;
  const left = [...b.items], pairs = a.items.map(i => { const at = left.findIndex(x => x.certification && i.certification && label(x.certification) === label(i.certification)); return [i, left.splice(at < 0 ? 0 : at, 1)[0]]; }).concat(left.map(x => [undefined, x]));
  pairs.forEach(([x, y], n) => FIELDS.forEach(([k, l]) => rows.push([many ? `${l} ${n + 1}` : l, value(k, x?.[k]), value(k, y?.[k])])));
  const differ = ([, x, y, info]) => !info && (x || '').toLowerCase() !== (y || '').toLowerCase(), n = rows.filter(differ).length;
  show(`${count()}<div><div class="strip"><h2 tabindex="-1">${n ? `${n} ${n === 1 ? 'difference' : 'differences'} between the two` : 'Both ways gave the same result'}</h2><span>${esc(cur.pdf)}</span></div>
  <div class="cmp"><table><thead><tr><th></th><th>Jev + LLM</th><th>LLM only</th></tr></thead><tbody>${rows.map(r => `<tr class="${differ(r) ? 'dif' : ''}"><th scope="row">${r[0]}</th><td>${esc(r[1]) || '–'}</td><td>${esc(r[2]) || '–'}</td></tr>`).join('')}</tbody></table></div>
  <p class="note">Jev + LLM took ${Object.entries(PARTS).filter(([k]) => k in a.times).map(([k, l]) => `${secs(a.times[k])} for ${l}`).join(', ')}.</p>
  <div class="acts pad"><button class="btn" data-use="gates">Use the Jev + LLM result</button><button class="btn" data-use="llm">Use the LLM only result</button><button class="btn alt" data-a="next">Discard this file</button></div></div>`);
}

// ---------- checking and saving
const WARN = { check_id: ['id', 'Some letters look alike (I, l, 1, O, 0). Compare it with the page.'], hidden_text_differs: ['id', 'The text inside this PDF doesn’t match the page. Compare the ID.'], ambiguous_date: ['iss', 'It isn’t clear which number is the day and which is the month.'], dates_out_of_order: ['exp', 'The expiry date is before the issue date. Check both.'] };
// The certifications we know or already list under this name.
const listed = name => [...data.known, ...data.held.map(h => ({ name: h.certification, provider: h.provider, category: h.category }))].filter(k => label(k.name) === label(name));
// One certification under two provider names would show up twice in the list, so ask before that happens.
function twice(x, n) {
  const all = listed(x.cert); if (!x.cert.trim() || !all.length || all.some(k => label(k.provider) === label(x.prov))) return '';
  return `<p class="dup">Already listed under ${esc(all[0].provider)}. <button type="button" class="lk" data-prov="${esc(all[0].provider)}" data-for="${n}">Use ${esc(all[0].provider)}</button></p>`;
}
function check(r) {
  const s = cur, cv = r.kind === 'resume', known = n => listed(n)[0];
  s.who = r.name || ''; s.kind = r.kind;
  s.items = (r.items.length ? r.items : [{}]).map(i => ({ cert: i.certification || '', prov: i.provider || '', cat: known(i.certification || '')?.category || 'Other', iss: i.issued || '', exp: i.expires || '', id: i.credential_id || '', never: false }));
  const warn = Object.fromEntries((r.flags || []).filter(f => WARN[f]).map(f => WARN[f]));
  const item = (x, n) => {
    const field = (k, label, type = 'text', more = '') => `<label class="f">${label}<input id="${k}${n}" data-n="${n}" data-k="${k}" type="${type}" value="${esc(x[k])}" ${more}>${warn[k] ? `<small class="q">${warn[k]}</small>` : ''}<span class="e" id="${k}${n}-e"></span></label>`;
    return `<fieldset id="fs${n}">${s.items.length > 1 || cv ? `<div class="fh"><h3>Certification ${n + 1}</h3><button type="button" class="lk" data-rm="${n}">Leave out</button></div>` : ''}<div class="grid"><div class="full">${field('cert', 'Certification name', 'text', 'list="certn" autocomplete="off"')}</div><div>${field('prov', 'Provider')}<div id="dup${n}" role="status">${twice(x, n)}</div></div><label class="f">Category<select id="cat${n}" data-n="${n}" data-k="cat">${data.categories.map(c => `<option ${c === x.cat ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></label>${field('iss', 'Issue date (optional)', 'date')}<div>${field('exp', 'Expiry date', 'date')}<label class="tick"><input type="checkbox" id="never${n}" data-n="${n}" data-k="never">No expiry</label></div><div class="full">${field('id', 'Credential ID (optional)')}</div></div></fieldset>`;
  };
  const why = r.outcome === 'help' ? `<p class="note look"><b>Please look closely.</b> ${esc(r.reason ? r.reason[0].toUpperCase() + r.reason.slice(1) + '.' : 'This certification isn’t on our list yet, or a detail is missing.')} ${esc(r.hint ? r.hint + '.' : '')}</p>` : r.outcome === 'block' ? '<p class="note look"><b>This file was blocked at first.</b> Fill in the details yourself if it really is a certificate.</p>' : '';
  show(`${count()}<form id="cf" novalidate><div class="strip"><h2 tabindex="-1">Check the details before adding</h2><span>${esc(s.pdf)}</span></div>${timeStrip(r.times)}${why}<p class="note">${cv ? 'These came from a resume, so they’ll be marked “No certificate yet” until the certificate itself is dropped in.' : 'Compare with the page and correct anything that was misread. Nothing is added until you confirm.'}</p><div class="check"><div class="plate">${s.pages.map((_, n) => `<div class="paper" style="margin-bottom:14px"><img src="/api/jobs/${s.id}/pages/${n}?t=${Date.now()}" alt="Page ${n + 1} of your file" loading="lazy"></div>`).join('')}<p>${cv ? 'The resume itself is not kept' : `Will be stored as ${esc(s.pdf)}`}</p></div><div class="fm"><div class="grid"><label class="f full">Name<input id="who" list="people" value="${esc(s.who)}" autocomplete="off">${s.who ? '' : '<small class="q">No name was found.</small>'}<span class="e" id="who-e"></span></label></div>${s.items.map(item).join('')}<div role="alert"><p class="e" id="save-e" style="margin-top:14px"></p></div><div class="acts"><button class="btn" id="save">Add to the list</button><button type="button" class="btn alt" data-a="next">Discard this file</button></div></div></div></form>`);
}
function validate() {
  let first;
  const say = (id, m) => { const el = $(id); $(id + '-e').textContent = m; el.setAttribute('aria-invalid', !!m); if (m) first ||= el; };
  say('who', cur.who.trim() ? '' : 'Enter the person’s name.');
  cur.items.forEach((x, n) => {
    if (x.out) return;
    say('cert' + n, x.cert.trim() ? '' : 'Enter the certification name.'); say('prov' + n, x.prov.trim() ? '' : 'Enter the provider.');
    say('exp' + n, x.never ? '' : !x.exp ? 'No expiry date was found. Enter one or tick “No expiry”.' : x.iss && x.exp < x.iss ? 'Expiry can’t be before the issue date.' : '');
  });
  first?.focus(); return !first;
}
async function save() {
  const s = cur, items = s.items.filter(x => !x.out); $('save').disabled = true; $('save-e').textContent = '';
  try {
    const out = await api(`jobs/${s.id}/confirm`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: s.who, kind: s.kind, items: items.map(x => ({ certification: x.cert, provider: x.prov, category: x.cat, issued: x.iss || null, expires: x.never ? null : x.exp || null, credential_id: x.id.trim() || null })) }) });
    s.saved = true; if (s !== cur) return;
    show(`<div class="done"><div class="strip"><h2 tabindex="-1">${esc(out.person)}’s details are saved</h2></div><ul>${items.map((x, n) => `<li><b>${esc(x.cert)}</b><span>${esc(out.items[n])}</span></li>`).join('')}</ul><div class="acts">${queue.length ? '<button class="btn" data-a="next">Go to the next file</button>' : '<a class="btn" href="#certifications" style="text-decoration:none">See the list</a><button class="btn alt" data-a="next">Drop another file</button>'}</div></div>`);
  } catch (e) { if (s === cur && $('save')) { $('save').disabled = false; $('save-e').textContent = e.message; } }
}

// ---------- events
stage.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const { a, use, rm, prov } = b.dataset;
  if (prov !== undefined) { const n = b.dataset.for; $('prov' + n).value = cur.items[n].prov = prov; $('dup' + n).innerHTML = ''; $('prov' + n).focus(); }
  if (a === 'cancel') idle();
  if (a === 'next') next();
  if (a === 'again') { const f = cur.file; leave(); read(f); }
  if (a === 'appeal') check(cur.result);
  if (use) check(cur.results[use]);
  if (rm) { cur.items[rm].out = true; if (cur.items.every(x => x.out)) next(); else { $('fs' + rm).remove(); $('who').focus(); } }
});
stage.addEventListener('input', e => {
  const t = e.target, { n, k } = t.dataset;
  if (t.id === 'who') cur.who = t.value;
  if (!k) return;
  cur.items[n][k] = k === 'never' ? t.checked : t.value;
  if (k === 'cert' || k === 'prov') $('dup' + n).innerHTML = twice(cur.items[n], n);
  if (k === 'never') { $('exp' + n).disabled = t.checked; if (t.checked) { $('exp' + n).value = cur.items[n].exp = ''; $('exp' + n + '-e').textContent = ''; $('exp' + n).removeAttribute('aria-invalid'); } }
});
stage.addEventListener('change', e => {
  if (e.target.id === 'file') take(e.target.files);
  if (e.target.name === 'route') { chosen = e.target.value; try { localStorage.setItem('route', chosen); } catch { /* private window */ } }
});
stage.addEventListener('submit', e => { e.preventDefault(); if (validate()) save(); });
addEventListener('dragover', e => { e.preventDefault(); $('zone')?.classList.add('over'); });
addEventListener('dragleave', e => { if (!e.relatedTarget) $('zone')?.classList.remove('over'); });
addEventListener('drop', e => { e.preventDefault(); $('zone')?.classList.remove('over'); if ($('zone') && !$('drop').hidden) take(e.dataTransfer.files); });
addEventListener('pagehide', () => { if (cur?.id && !cur.saved) fetch('/api/jobs/' + cur.id, { method: 'DELETE', keepalive: true }); });
