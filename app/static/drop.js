import { $, api, data, esc, fmt, label, onLive } from './shared.js';
import { gridScan, wait } from './scan.js';

const STEPS = { ocr: 'Turning the page into text', jev: 'Jev is picking the details', llm: 'Asking the LLM about what’s unclear', logo: 'Looking for a provider logo', llm_only: 'The LLM is reading the page' };
const PARTS = { ocr: 'OCR', jev: 'Jev', llm: 'LLM', logo: 'Logo check' };
const FIELDS = [['certification', 'Certification'], ['provider', 'Provider'], ['issued', 'Issue date'], ['expires', 'Expiry date'], ['credential_id', 'Credential ID']];
const stage = $('stage'), secs = s => s < 0.095 ? s.toFixed(2) + ' s' : s.toFixed(1) + ' s';
let missing = [], run = 0, cur = null, skipped = [];  // cur is the file on the screen
let batch = [], board = null, boardTick = 0, said = '';  // several files at once: all of them, and the page that shows them

const show = html => { stage.innerHTML = html; scrollTo(0, 0); stage.querySelector('[tabindex="-1"]')?.focus({ preventScroll: true }); };
const top = () => batch.length ? `${said ? `<p class="saidb" role="status">${esc(said)}</p>` : ''}<p class="cnt"><button class="lk" data-a="board">All files</button><span id="left">${left()}</span></p>` : '';
const isReady = s => s.state === 'ready' || s.state === 'blocked', busy = s => ['new', 'sending', 'reading'].includes(s.state);
const left = () => [[batch.filter(s => isReady(s) && s !== cur).length, 'more ready to check'], [batch.filter(busy).length, 'still being read']].filter(([n]) => n).map(x => x.join(' ')).join(', ') || 'This is the last one';
const okType = n => /\.(pdf|png|jpe?g)$/i.test(n);
const value = (k, v) => k === 'issued' || k === 'expires' ? fmt(v) : v || '';
const timeStrip = t => `<dl class="time"><div class="tot"><dt>Processing time</dt><dd>${secs(t.total)}</dd></div>${Object.entries(PARTS).filter(([k]) => k in t).map(([k, n]) => `<div><dt>${n}</dt><dd>${secs(t[k])}</dd></div>`).join('')}</dl>`;

// ---------- the drop page
export async function startDrop() {
  let error = '';
  try {
    const c = await api('config'); missing = c.missing;
    $('sent').textContent = c.mode === 'gates' ? 'Names go to Jev. Only pages that Jev is unsure about go to OpenAI.' : c.mode === 'llm' ? 'Every page is sent to OpenAI to be read.' : 'Names go to Jev, and every page is sent to OpenAI.';
  } catch (e) { error = e.message; }
  if (missing.length) error = `The ${missing.join(' and ')} key is missing. Add it to the .env file and restart the server.`;
  idle(error);
}
export function leaveDone() { if (stage.querySelector('.done')) idle(); }

function idle(error = '') {
  leave(); batch.forEach(forget); batch = []; board = null; said = ''; clearInterval(boardTick);
  show(`<div class="idle"><div class="intro"><h1 tabindex="-1">Add a certificate</h1><p class="lead">Drop it in, check what was read, and it joins the team list. A resume works too.</p><div role="alert">${error ? `<p class="err">${esc(error)}</p>` : ''}</div>
  <dl class="spec"><div><dt>Accepts</dt><dd>PDF, PNG or JPEG, up to 20 MB</dd></div><div><dt>Reads</dt><dd>Name, certification, provider, dates and ID</dd></div></dl></div>
  <div class="dropc"><input type="file" id="file" multiple accept=".pdf,.png,.jpg,.jpeg"><label class="zone" for="file" id="zone"><i class="fr"></i><b>Drop files here</b><span>One or several at once</span><span class="btn">Choose files</span></label></div></div>`);
}
function take(files) {
  files = [...files]; if (!files.length) return;
  const good = files.filter(f => okType(f.name)), bad = files.filter(f => !okType(f.name)).map(f => f.name);
  if (!good.length) return idle(`${bad.join(', ')} can’t be added. Only PDF, PNG and JPEG files are accepted.`);
  skipped = bad;
  if (good.length === 1 && !batch.length) return void read(good[0]);
  batch.push(...good.map(entry)); showBoard(); sendAll();
}
const entry = file => ({ file, name: file.name, pdf: file.name.replace(/\.[^.]+$/, '.pdf'), state: 'new' });
function forget(s, options) {  // here and on the server
  s.stop?.(); s.gone = true; clearInterval(s.tick);
  if (s.id && !s.saved) fetch('/api/jobs/' + s.id, { method: 'DELETE', ...options }).catch(() => {});
}
function leave() { run++; if (cur && !batch.includes(cur)) forget(cur); cur = null; }
function next() {  // the next file that is ready to be checked, or all files when none is
  if (!batch.length) return idle();
  if (cur && !cur.saved) { forget(cur); cur.state = 'gone'; }
  const at = batch.indexOf(cur), s = [...batch.slice(at + 1), ...batch.slice(0, at + 1)].find(isReady); leave();
  s ? openFile(s) : showBoard();
}

// ---------- sending a file and following it
async function send(s) {
  const body = new FormData(); body.append('file', s.file);
  s.id = (await api('files', { method: 'POST', body })).id;
  if (s.gone) forget(s);
}
// Tells `each` whenever something changed, until the file is read. Live messages say when to look again.
// The slow check every few seconds is for a lost connection.
async function follow(s, each) {
  let news = false, notify = () => {};
  s.stop = onLive(m => { if (m.job === s.id || m.type === 'hello') { news = true; notify(); } });
  try {
    while (true) {
      const job = await api('jobs/' + s.id); if (s.gone) return;
      s.job = job; each(job);
      if (job.status === 'done' || job.status === 'error') return;
      if (!news) await Promise.race([new Promise(r => { notify = r; }), wait(4000)]);
      news = false; if (s.gone) return;
    }
  } finally { s.stop(); }
}
const doing = job => job.step ? (job.route === 'both' ? (job.results.gates ? 'Second way: ' : 'First way: ') : '') + (STEPS[job.step] || '') : 'Waiting for its turn';
const picture = (s, n) => `/api/jobs/${s.id}/pages/${n}?t=${Date.now()}`;
function keep(s) { s.results = s.job.results; s.pages = s.job.pages; return s.result = s.results.gates || s.results.llm; }

// ---------- several files at once
const CARDS = 12;  // more would make the page endless; the rest follow as these are finished
function sendAll() {  // four at a time, because a browser opens only a few connections
  const one = async () => {
    for (let s; s = batch.find(x => x.state === 'new' && !x.gone);) {
      s.state = 'sending'; dress(s);
      try { await send(s); } catch (e) { s.state = 'error'; s.error = e.message; dress(s); continue; }
      if (s.gone) continue;
      s.state = 'reading'; dress(s); watch(s);
    }
  };
  for (let n = 0; n < 4; n++) one();
}
async function watch(s) {
  try { await follow(s, job => { if (job.step) s.since ??= performance.now(); s.now = doing(job); dress(s); }); }
  catch (e) { s.state = 'error'; s.error = e.message; return dress(s); }
  if (s.gone) return;
  if (s.job.status === 'error') { s.state = 'error'; s.error = s.job.error; } else s.state = keep(s).outcome === 'block' && s.job.route !== 'both' ? 'blocked' : 'ready';
  dress(s);
}
function showBoard() {
  if (batch.every(s => s.state === 'saved' || s.state === 'gone')) return finished();
  if (!board) {
    board = document.createElement('div'); board.className = 'board';
    board.innerHTML = `<div class="bhd"><div><h1 tabindex="-1" id="bh"></h1><p id="bs" role="status"></p></div><div class="acts"><button class="btn" id="bn" data-a="next" hidden></button><button class="btn alt" data-a="cancel">Cancel the rest</button></div></div><p class="err" id="bk" hidden></p><ul class="cards" id="cards"></ul><p class="note" id="bm" hidden></p><div id="ba"></div>`;
    boardTick = setInterval(() => { for (const s of batch) if (s.state === 'reading' && s.since && s.card) s.card.querySelector('.sec').textContent = secs((performance.now() - s.since) / 1000); }, 100);
  }
  stage.replaceChildren(board); scrollTo(0, 0); batch.forEach(dress); said = '';
  if (skipped.length) { $('bk').textContent = `Skipped ${skipped.join(', ')}. Only PDF, PNG and JPEG files are accepted.`; skipped = []; $('bk').hidden = false; }
  $('bh').focus({ preventScroll: true });
}
function paintBoard() {
  if ($('left')) $('left').textContent = left();
  if (!board?.isConnected) return;
  const on = batch.filter(s => s.state !== 'saved' && s.state !== 'gone'), saved = batch.filter(s => s.saved), reading = on.filter(busy).length, ready = on.filter(isReady).length;
  $('bh').textContent = reading ? `Reading ${reading} ${reading === 1 ? 'file' : 'files'}` : ready ? `${ready} ${ready === 1 ? 'file is' : 'files are'} ready to check` : 'These files couldn’t be read';
  $('bs').textContent = reading ? (ready ? `${ready} ready to check. You can start while the rest is being read.` : 'You can check the first one as soon as it is read.') : saved.length ? `${saved.length} added so far.` : ready ? 'Nothing is added until you confirm.' : '';
  $('bn').hidden = !ready; $('bn').textContent = ready === 1 ? 'Check it' : 'Check them one by one';
  const show = on.slice(0, CARDS);
  for (const s of batch) if (s.card && !show.includes(s)) { s.card.remove(); s.card = s.scan = null; }
  for (const s of show) if (!s.card) { s.card = cardOf(s); $('cards').append(s.card); }
  $('bm').hidden = on.length <= CARDS; $('bm').textContent = `And ${on.length - CARDS} more. They move up as you finish these.`;
  $('ba').innerHTML = saved.length ? `<div class="strip"><h2>Added to the list</h2><span>${saved.length}</span></div><p class="note">${esc(saved.slice(-8).map(s => s.who).join(', '))}${saved.length > 8 ? ` and ${saved.length - 8} more` : ''}</p>` : '';
}
function cardOf(s) {
  const li = document.createElement('li'); li.className = 'card';
  li.innerHTML = `<div class="thumb"><em>${esc(s.name.split('.').pop().toUpperCase())}</em></div><div class="cap"><b title="${esc(s.name)}">${esc(s.pdf)}</b><span class="sec"></span></div><p class="now"></p><div class="does"></div>`;
  return li;
}
function dress(s) {  // makes a card show where its file is now
  paintBoard(); const c = s.card; if (!c || !board?.isConnected) return;
  if (s.id && !c.querySelector('.paper')) {
    const thumb = c.querySelector('.thumb'), ext = thumb.innerHTML; thumb.innerHTML = `<div class="paper"><img src="${picture(s, 0)}" alt=""></div>`;
    thumb.querySelector('img').onerror = () => { thumb.innerHTML = ext; thumb.firstChild.className = 'paper no'; };  // it can't be opened
  }
  c.dataset.state = s.state;
  const r = s.result, i = r?.items[0], n = r?.items.length, now = c.querySelector('.now'), does = c.querySelector('.does');
  now.textContent = s.state === 'new' ? 'Waiting to be sent' : s.state === 'sending' ? 'Sending' : s.state === 'reading' ? s.now || 'Waiting for its turn' : s.state === 'error' ? s.error : s.state === 'blocked' ? 'Blocked: this doesn’t look like a certification' : [r.name || 'No name found', n > 1 ? `${n} certifications` : i?.certification || 'needs your help'].join(', ');
  const want = s.state === 'error' ? 'error' : isReady(s) ? s.state : '';
  if (does.dataset.is !== want) {
    does.dataset.is = want; const id = batch.indexOf(s);
    does.innerHTML = want === 'error' ? `<button class="lk" data-retry="${id}">Try again</button><button class="lk" data-out="${id}">Leave out</button>` : want ? `<button class="lk" data-open="${id}" aria-label="${want === 'blocked' ? 'See why' : 'Check'} ${esc(s.pdf)}">${want === 'blocked' ? 'See why' : 'Check'}</button>` : '';
  }
  if (s.state === 'error') c.querySelector('.sec').textContent = '';
  if (r) c.querySelector('.sec').textContent = secs(r.times.total);
  if (s.state === 'reading' && s.since && !s.scan) startScan(s);
  if (!busy(s) && s.scan && !s.scan.ended) endScan(s);
}
async function startScan(s) {
  s.scan = {}; const mine = s.scan, paper = s.card.querySelector('.paper'), pic = paper.querySelector('img'); if (!pic) return;
  await pic.decode().catch(() => {}); if (s.scan !== mine || mine.ended || !paper.isConnected) { if (s.scan === mine && !mine.ended) s.scan = null; return; }
  mine.grid = gridScan(paper);
}
async function endScan(s) {  // the frame locks on to what was found, on every page at the same time
  const { scan, card } = s; scan.ended = true; if (!scan.grid) return;
  scan.grid.stopWave();
  if (s.pages?.[0]) {  // the page was sideways: show it upright
    const paper = card.querySelector('.paper'), pic = paper.firstChild; pic.src = picture(s, 0); await pic.decode().catch(() => {});
    if (!card.isConnected) return; paper.querySelector('.scan').remove(); scan.grid = gridScan(paper); scan.grid.stopWave();
  }
  if (s.state === 'ready') for (const b of (s.result.boxes || []).filter(b => b.page === 0).slice(0, 6)) { if (!card.isConnected) break; await scan.grid.lock(b.box); await wait(160); }
  scan.grid.end();
}
function openFile(s) {
  cur = s; run++;
  if (s.job.route === 'both') return compare();
  if (s.state !== 'blocked') return check(s.result);
  show(`${top()}<div class="read"><div class="plate"><div class="paper"><img src="${picture(s, 0)}" alt="Your file"></div></div><div><div class="strip"><h2 tabindex="-1">Finished reading</h2><span>${esc(s.pdf)}</span></div>${timeStrip(s.result.times)}<div id="after"></div></div></div>`); said = '';
  blocked(s.result);
}
function finished() {
  const saved = batch.filter(s => s.saved); board = null; clearInterval(boardTick);
  if (!saved.length) return idle();
  show(`<div class="done"><div class="strip"><h2 tabindex="-1">${saved.length} ${saved.length === 1 ? 'file is' : 'files are'} added to the list</h2></div><ul>${saved.map(s => `<li><b>${esc(s.who)}</b><span>${esc(s.items.filter(x => !x.out).map(x => x.cert).join(', '))}</span></li>`).join('')}</ul><div class="acts"><a class="btn" href="#certifications" style="text-decoration:none">See the list</a><button class="btn alt" data-a="cancel">Drop more files</button></div></div>`);
  batch = []; said = '';
}

// ---------- one file on its own
async function read(file) {
  const me = ++run, live = () => me === run, s = cur = entry(file), ext = file.name.split('.').pop().toUpperCase();
  show(`<div class="send"><h1 tabindex="-1" id="sh">Sending your file</h1><div class="chute"><div class="sheet" id="sheet"><em id="ext">${esc(ext)}</em><small>${esc(s.name)}</small></div></div><div class="bar"><i id="bi"></i></div><p role="status">Uploading ${esc(s.name)}</p>${skipped.length ? `<p class="err">Skipped ${esc(skipped.join(', '))}. Only PDF, PNG and JPEG files are accepted.</p>` : ''}<button class="btn alt" data-a="cancel">Cancel</button></div>`);
  skipped = []; $('bi').style.width = '45%';
  try { await Promise.all([send(s), wait(600)]); } catch (e) { if (live()) idle(e.message); return; }
  if (!live()) return;
  if (ext !== 'PDF') { $('sheet').classList.add('pdf'); $('ext').textContent = 'PDF'; $('sheet').querySelector('small').textContent = s.pdf; await wait(350); if (!live()) return; }
  $('sheet').classList.add('go'); $('bi').style.width = '100%'; await wait(650); if (!live()) return;

  const started = performance.now();
  show(`<div class="read"><div class="plate"><div class="paper"><img id="pic" src="${picture(s, 0)}" alt="Your file"></div><p class="pgn" id="pgn"></p></div><div><div class="strip"><h2 tabindex="-1" id="rh">Reading your file</h2><span>${esc(s.pdf)}</span></div><dl class="time" id="tm"><div class="tot"><dt>Reading for</dt><dd id="tick">0.0 s</dd></div><div><dt>Now</dt><dd id="now" style="font:500 15px var(--mono);color:inherit" role="status">Waiting for its turn</dd></div></dl><ul class="found" id="fd">${[['', 'Name'], ...FIELDS].map(f => `<li class="wait"><span>${f[1]}</span><b>Looking…</b></li>`).join('')}</ul><div id="after" role="alert"></div><div class="acts" id="ca"><button class="btn alt" data-a="cancel">Cancel</button></div></div></div>`);
  s.tick = setInterval(() => { if ($('tick')) $('tick').textContent = secs((performance.now() - started) / 1000); }, 100);
  const paper = stage.querySelector('.paper'); await $('pic').decode().catch(() => {}); if (!live()) return;
  let scan = gridScan(paper), shown = 0;

  try { await follow(s, job => { if (live() && job.step) $('now').textContent = doing(job); }); } catch (e) { if (live()) failed(e.message); return; }
  if (!live()) return;
  const job = s.job; clearInterval(s.tick); scan.stopWave();
  if (job.status === 'error') { $('rh').textContent = 'This file couldn’t be read'; return stop('This file couldn’t be read', job.error, true); }

  const r = keep(s), label = job.route === 'both' ? 'Jev + LLM' : '';
  $('tm').outerHTML = timeStrip(r.times); $('rh').textContent = 'Finished reading';
  if (label) stage.querySelector('.strip span').textContent = label;
  if (job.pages[0]) { $('pic').src = picture(s, 0); await $('pic').decode().catch(() => {}); scan.end(); scan = gridScan(paper); scan.stopWave(); }
  const many = r.items.length > 1 || r.kind === 'resume';
  const rows = [['name', 'Name', r.name, 1], ...(many ? r.items.map((i, n) => ['certification', `Certification ${n + 1}`, i.certification, n + 1]) : FIELDS.map(([k, l]) => [k, l, value(k, r.items[0]?.[k]), 1]))];
  $('fd').innerHTML = rows.map(x => `<li class="wait"><span>${x[1]}</span><b>…</b></li>`).join('');
  for (const [n, [k, , v, item]] of rows.entries()) {
    const at = r.boxes.find(b => (b.field === k && b.item === item) || (r.kind === 'resume' && b.field === `${k} ${item}`));
    if (at && v) {
      if (at.page !== shown) { paper.querySelectorAll('.lock').forEach(x => x.remove()); $('pic').src = picture(s, at.page); await $('pic').decode().catch(() => {}); if (!live()) return; paper.querySelector('.scan').remove(); scan = gridScan(paper); scan.stopWave(); shown = at.page; }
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
  $('after').innerHTML = `<div class="block"><h2>${esc(title)}</h2><p>${esc(text)}</p><div class="acts">${retry ? '<button class="btn" data-a="again">Try again</button>' : ''}<button class="btn alt" data-a="next">Drop another file</button></div></div>`;
}
function failed(text) {
  clearInterval(cur?.tick);
  stop('This file couldn’t be read', text, true);
}
function blocked(r) {
  const why = r.reason ? r.reason[0].toUpperCase() + r.reason.slice(1) + (/[.!?]$/.test(r.reason) ? '' : '.') : '';
  $('ca')?.remove();
  $('after').innerHTML = `<div class="block"><h2>This file was blocked</h2><p>${esc(why || 'It doesn’t look like a certification.')} Nothing was added to the list.</p><div class="acts"><button class="btn" data-a="next">${batch.length ? 'Leave it out' : 'Try another file'}</button><button class="btn alt" data-a="appeal">This is a certificate</button></div></div>`;
  $('after').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

// ---------- comparing both ways
const OUTCOME = { read: 'Read', help: 'Needs a person', block: 'Blocked' };
function compare() {
  const { gates: a, llm: b } = cur.results, rows = [['Result', OUTCOME[a.outcome], OUTCOME[b.outcome]], ['Processing time', secs(a.times.total), secs(b.times.total), 1], ['Reason', a.reason, b.reason, 1], ['Name', a.name, b.name]], many = Math.max(a.items.length, b.items.length) > 1;
  const left = [...b.items], pairs = a.items.map(i => { const at = left.findIndex(x => x.certification && i.certification && label(x.certification) === label(i.certification)); return [i, left.splice(at < 0 ? 0 : at, 1)[0]]; }).concat(left.map(x => [undefined, x]));
  pairs.forEach(([x, y], n) => FIELDS.forEach(([k, l]) => rows.push([many ? `${l} ${n + 1}` : l, value(k, x?.[k]), value(k, y?.[k])])));
  const differ = ([, x, y, info]) => !info && (x || '').toLowerCase() !== (y || '').toLowerCase(), n = rows.filter(differ).length;
  show(`${top()}<div><div class="strip"><h2 tabindex="-1">${n ? `${n} ${n === 1 ? 'difference' : 'differences'} between the two` : 'Both ways gave the same result'}</h2><span>${esc(cur.pdf)}</span></div>
  <div class="cmp"><table><thead><tr><th></th><th>Jev + LLM</th><th>LLM only</th></tr></thead><tbody>${rows.map(r => `<tr class="${differ(r) ? 'dif' : ''}"><th scope="row">${r[0]}</th><td>${esc(r[1]) || '–'}</td><td>${esc(r[2]) || '–'}</td></tr>`).join('')}</tbody></table></div>
  <p class="note">Jev + LLM took ${Object.entries(PARTS).filter(([k]) => k in a.times).map(([k, l]) => `${secs(a.times[k])} for ${l}`).join(', ')}.</p>
  <div class="acts pad"><button class="btn" data-use="gates">Use the Jev + LLM result</button><button class="btn" data-use="llm">Use the LLM only result</button><button class="btn alt" data-a="next">Discard this file</button></div></div>`); said = '';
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
  if (s.from !== r) { s.from = r; s.who = r.name || ''; s.kind = r.kind; s.items = (r.items.length ? r.items : [{}]).map(i => ({ cert: i.certification || '', prov: i.provider || '', cat: known(i.certification || '')?.category || 'Other', iss: i.issued || '', exp: i.expires || '', id: i.credential_id || '', never: false })); }
  const warn = Object.fromEntries((r.flags || []).filter(f => WARN[f]).map(f => WARN[f]));
  const item = (x, n) => {
    if (x.out) return '';
    const field = (k, label, type = 'text', more = '') => `<label class="f">${label}<input id="${k}${n}" data-n="${n}" data-k="${k}" type="${type}" value="${esc(x[k])}" ${more}>${warn[k] ? `<small class="q">${warn[k]}</small>` : ''}<span class="e" id="${k}${n}-e"></span></label>`;
    return `<fieldset id="fs${n}">${s.items.length > 1 || cv ? `<div class="fh"><h3>Certification ${n + 1}</h3><button type="button" class="lk" data-rm="${n}">Leave out</button></div>` : ''}<div class="grid"><div class="full">${field('cert', 'Certification name', 'text', 'list="certn" autocomplete="off"')}</div><div>${field('prov', 'Provider')}<div id="dup${n}" role="status">${twice(x, n)}</div></div><label class="f">Category<select id="cat${n}" data-n="${n}" data-k="cat">${data.categories.map(c => `<option ${c === x.cat ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></label>${field('iss', 'Issue date (optional)', 'date')}<div>${field('exp', 'Expiry date', 'date', x.never ? 'disabled' : '')}<label class="tick"><input type="checkbox" id="never${n}" data-n="${n}" data-k="never" ${x.never ? 'checked' : ''}>No expiry</label></div><div class="full">${field('id', 'Credential ID (optional)')}</div></div></fieldset>`;
  };
  const why = r.outcome === 'help' ? `<p class="note look"><b>Please look closely.</b> ${esc(r.reason ? r.reason[0].toUpperCase() + r.reason.slice(1) + '.' : 'This certification isn’t on our list yet, or a detail is missing.')} ${esc(r.hint ? r.hint + '.' : '')}</p>` : r.outcome === 'block' ? '<p class="note look"><b>This file was blocked at first.</b> Fill in the details yourself if it really is a certificate.</p>' : '';
  show(`${top()}<form id="cf" novalidate><div class="strip"><h2 tabindex="-1">Check the details before adding</h2><span>${esc(s.pdf)}</span></div>${timeStrip(r.times)}${why}<p class="note">${cv ? 'These came from a resume, so they’ll be marked “No certificate yet” until the certificate itself is dropped in.' : 'Compare with the page and correct anything that was misread. Nothing is added until you confirm.'}</p><div class="check"><div class="plate">${s.pages.map((_, n) => `<div class="paper" style="margin-bottom:14px"><img src="/api/jobs/${s.id}/pages/${n}?t=${Date.now()}" alt="Page ${n + 1} of your file" loading="lazy"></div>`).join('')}<p>${cv ? 'The resume itself is not kept' : `Will be stored as ${esc(s.pdf)}`}</p></div><div class="fm"><div class="grid"><label class="f full">Name<input id="who" list="people" value="${esc(s.who)}" autocomplete="off">${s.who ? '' : '<small class="q">No name was found.</small>'}<span class="e" id="who-e"></span></label></div>${s.items.map(item).join('')}<div role="alert"><p class="e" id="save-e" style="margin-top:14px"></p></div><div class="acts"><button class="btn" id="save">Add to the list</button><button type="button" class="btn alt" data-a="next">Discard this file</button></div></div></div></form>`); said = '';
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
    s.saved = true; s.state = 'saved';
    if (batch.length) { said = `${out.person}’s details are saved.`; paintBoard(); if (s === cur) next(); return; }
    if (s !== cur) return;
    show(`<div class="done"><div class="strip"><h2 tabindex="-1">${esc(out.person)}’s details are saved</h2></div><ul>${items.map((x, n) => `<li><b>${esc(x.cert)}</b><span>${esc(out.items[n])}</span></li>`).join('')}</ul><div class="acts"><a class="btn" href="#certifications" style="text-decoration:none">See the list</a><button class="btn alt" data-a="next">Drop another file</button></div></div>`);
  } catch (e) { if (s === cur && $('save')) { $('save').disabled = false; $('save-e').textContent = e.message; } }
}

// ---------- events
stage.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const { a, use, rm, prov, open, retry, out } = b.dataset;
  if (open) openFile(batch[open]);
  if (retry) { const s = batch[retry], at = +retry; forget(s); batch[at] = Object.assign(entry(s.file), { card: null }); s.card?.replaceWith(batch[at].card = cardOf(batch[at])); dress(batch[at]); sendAll(); }
  if (out) { const s = batch[out]; forget(s); s.state = 'gone'; showBoard(); }
  if (a === 'board') { leave(); showBoard(); }
  if (prov !== undefined) { const n = b.dataset.for; $('prov' + n).value = cur.items[n].prov = prov; $('dup' + n).innerHTML = ''; $('prov' + n).focus(); }
  if (a === 'cancel') idle();
  if (a === 'next') next();
  if (a === 'again') { const { file } = cur; leave(); read(file); }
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
});
stage.addEventListener('submit', e => { e.preventDefault(); if (validate()) save(); });
addEventListener('dragover', e => { e.preventDefault(); $('zone')?.classList.add('over'); });
addEventListener('dragleave', e => { if (!e.relatedTarget) $('zone')?.classList.remove('over'); });
addEventListener('drop', e => { e.preventDefault(); $('zone')?.classList.remove('over'); if (($('zone') || board?.isConnected) && !$('drop').hidden) take(e.dataTransfer.files); });
addEventListener('pagehide', () => { for (const s of new Set([...batch, cur])) if (s && !s.gone) forget(s, { keepalive: true }); });
