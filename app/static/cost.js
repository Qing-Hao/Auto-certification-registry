import { $, api, byAlphabet, esc, onLive } from './shared.js';

const ROUTE = { gates: 'Jev + LLM', llm: 'LLM only' }, RESULT = { read: 'Read', help: 'Needs a person', block: 'Blocked' };
// Names of corrected details that would be unclear on their own.
const DETAIL = { Name: 'Person’s name', 'Left out': 'Extra entry' };
const SHOWN = 200, FIRST = 10;
let used = [], prices = {}, period = 30, error = '';
const opened = new Set();  // what is shown in full, so that a live update doesn't close it

const sum = v => v.reduce((a, b) => a + b, 0);
const median = v => { const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const secs = s => s === undefined ? '–' : (s < 0.095 ? s.toFixed(2) : s.toFixed(1)) + ' s';
const typical = rows => median(rows.map(r => r.times.total));
const plural = (n, one, many) => `${n.toLocaleString('en')} ${n === 1 ? one : many}`;
const files = rows => new Set(rows.map(r => r.job)).size;
const saved = rows => rows.filter(r => r.corrected), clean = rows => saved(rows).filter(r => !r.corrected.length);
const when = s => new Date(s).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: new Date(s).getFullYear() === new Date().getFullYear() ? undefined : 'numeric', hour: '2-digit', minute: '2-digit' });

const cost = rows => sum(rows.map(r => r.usd ?? 0)), priced = rows => rows.every(r => r.usd !== null), unpriced = rows => rows.every(r => r.usd === null);
const money = usd => usd >= 0.995 ? '$' + usd.toLocaleString('en', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : usd >= 0.0095 ? plural(Math.round(usd * 100), 'cent', 'cents') : usd ? 'less than 1 cent' : 'nothing';
// In tables every amount is in cents, because one file costs a small part of a cent.
const cents = rows => unpriced(rows) ? 'No price' : (priced(rows) ? '' : 'over ') + (cost(rows) * 100).toLocaleString('en', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
// A percentage says little about a few files. It only says 0% or 100% when that is exact.
const part = (n, of) => !of ? '–' : of < 5 ? `${n} of ${of}` : (n && n < of ? Math.min(99, Math.max(1, Math.round(n / of * 100))) : n / of * 100) + '%';

function figures(rows) {
  const s = saved(rows), n = rows.length, llm = rows.filter(r => r.times.llm !== undefined).length;
  const figure = (label, value, about) => `<div><dt>${label}</dt><dd>${value}</dd><dd class="ab">${about}</dd></div>`;
  return `<dl class="big">${figure('Needed no correction', part(clean(rows).length, s.length), !s.length ? 'No file has been saved yet' : s.length < 5 ? 'Files that were saved' : `${clean(rows).length} of ${s.length} saved files`)}
    ${figure('Time to read a file', secs(typical(rows)), n === 1 ? 'Only one file so far' : `Typical. The slowest took ${secs(Math.max(...rows.map(r => r.times.total)))}`)}
    ${figure('Needed the LLM', part(llm, n), llm === n ? 'It read every file' : !llm ? 'Jev read every file alone' : `${n < 5 ? '' : `${llm} of ${n} files. `}Jev read the rest alone`)}
    ${figure('Cost of 1,000 files', priced(rows) ? money(cost(rows) / n * 1000) : 'No price', priced(rows) ? `Estimated from ${n === 1 ? 'this file' : `these ${n} files`}` : 'Not every model has a price')}</dl>`;
}

function corrected(rows) {
  const count = new Map();
  for (const k of saved(rows).flatMap(r => r.corrected)) count.set(k, (count.get(k) || 0) + 1);
  const list = [...count].sort((a, b) => b[1] - a[1]).map(([k, n]) => [DETAIL[k] || esc(k), n]), top = list[0], most = list.filter(x => x[1] === top[1]).map(x => x[0]);
  if (!top) return `<h2>${saved(rows).length ? 'Nothing had to be corrected' : 'What gets corrected'}</h2><p>${saved(rows).length ? 'Every saved file was read without a mistake.' : 'You will see this after the first file is saved.'}</p>`;
  return `<h2>${top[1] > 1 ? `Corrected most often: ${most.length > 2 ? 'several details' : most.join(' and ')}` : 'What had to be corrected'}</h2><p>How many times each detail was wrong.${count.has('Left out') ? ' An extra entry was read, but the person left it out.' : ''}</p><ul class="bars">${list.map(([k, n]) => `<li><span>${k}</span><i><u style="width:${n / top[1] * 100}%"></u></i><b>${n}</b></li>`).join('')}</ul>`;
}

// Part of the page that opens. Its content is only made when it is open.
const fold = (key, name, head, inner) => `<details data-k="${esc(key)}" ${opened.has(key) ? 'open' : ''}><summary aria-label="${esc(name)}">${head}</summary>${opened.has(key) ? inner() : ''}</details>`;

function people(rows, both) {
  const all = opened.has('people'), names = [...Map.groupBy(saved(rows), r => r.person).keys()].map(who => [who, rows.filter(r => r.person === who)]);
  names.sort((a, b) => (all ? 0 : cost(b[1]) - cost(a[1])) || byAlphabet(a[0], b[0]));
  const rest = rows.filter(r => !r.corrected), list = [...(all ? names : names.slice(0, FIRST)), ...(rest.length ? [['', rest]] : [])], most = Math.max(...names.map(([, l]) => cost(l))) || 1;
  const line = ([who, l]) => {
    const name = who || 'Files nobody saved', n = files(l), s = saved(l).length, right = `${clean(l).length} of ${s}`, time = secs(typical(l)), unit = unpriced(l) ? '' : ' cents';
    return fold('who:' + who, `${name}. Cost: ${cents(l)}${unit}. ${plural(n, 'file', 'files')}. ${s ? right + ' needed no correction. ' : ''}Typical time: ${time}`,
      `<b class="${who ? '' : 'rest'}">${esc(name)}</b><i class="thin"><u style="width:${who ? cost(l) / most * 100 : 0}%"></u></i><span class="c">${cents(l)}<small>${unit}</small></span><span>${n}<small> ${n === 1 ? 'file' : 'files'}</small></span><span>${s ? `${right}<small> right</small>` : '–'}</span><span>${time}</span>`, () => fileTable(`Files of ${esc(name)}`, l, both));
  };
  return `<h2>Cost by person</h2><p>${all && names.length > FIRST ? 'From A to Z.' : 'Highest cost first.'} Open a person to see their files.</p><div class="lines"><div class="heads" aria-hidden="true"><span>Person</span><span>Cost in cents</span><span>Files</span><span>No correction</span><span>Typical time</span></div>${list.map(line).join('')}</div>`
    + (names.length > FIRST ? `<button class="more" data-k="people" aria-expanded="${all}">${all ? 'Show fewer' : `Show all ${names.length} people, A to Z`}</button>` : '');
}

function fileTable(name, rows, both, person = false) {
  const tokens = (r, k) => sum(r.calls.map(c => c[1][k])).toLocaleString('en');
  const words = [['File', r => esc(r.file)], person && ['Person', r => esc(r.person) || '–'], both && ['Read by', r => ROUTE[r.route] || esc(r.route)],
    ['Corrected', r => !r.corrected ? 'Not saved' : r.corrected.length ? `<span class="bad">${r.corrected.map(k => DETAIL[k] || esc(k)).join(', ')}</span>` : 'Nothing']].filter(Boolean);
  const numbers = [['Cost in cents', r => cents([r])], ['Time', r => secs(r.times.total)], ['OCR', r => secs(r.times.ocr)], ['Jev', r => secs(r.times.jev)], ['LLM', r => secs(r.times.llm)], ['Tokens in', r => tokens(r, 0)], ['Tokens out', r => tokens(r, 1)]];
  const last = [['Result', r => RESULT[r.outcome] || esc(r.outcome)], ['When', r => when(r.at)]];
  const cell = c => [...words.map(w => `<td>${c(w)}</td>`), ...numbers.map(w => `<td class="n">${c(w)}</td>`), ...last.map(w => `<td>${c(w)}</td>`)].join('');
  return `<p>${rows.length > SHOWN ? `The newest ${SHOWN} files. ` : 'Newest first. '}OCR turns the page into text. Jev finds the details. The LLM helps when Jev is unsure. Jev and the LLM are paid by the token, a small piece of text. “–” means none.</p>
    <div class="wide" tabindex="0" role="region" aria-label="${name}"><table><thead><tr>${cell(w => w[0]).replaceAll('<td', '<th scope="col"').replaceAll('</td', '</th')}</tr></thead><tbody>${rows.slice(0, SHOWN).map(r => `<tr>${cell(w => w[1](r))}</tr>`).join('')}</tbody></table></div>`;
}

function everyFile(rows, both) {
  const blocked = files(rows.filter(r => r.outcome === 'block')), note = plural(files(rows), 'file', 'files') + (blocked ? `, ${blocked} blocked` : '');
  return `<div class="every">${fold('files', `Every file. ${note}`, `<b>Every file</b><small>${note}</small>`, () => fileTable('Every file', rows, both, true))}</div>`;
}

function paint() {
  for (const b of $('period').children) b.setAttribute('aria-pressed', +b.dataset.d === period);
  const from = period ? Date.now() - period * 864e5 : 0, rows = used.filter(r => new Date(r.at) >= from), focused = document.activeElement.closest('[data-k]')?.dataset.k;
  if (error || !rows.length) {
    $('say').textContent = error ? 'The numbers can’t be shown' : used.length ? 'Nothing read in this period' : 'Nothing read yet'; $('foot').textContent = 'Costs are estimates from list prices.';
    return void ($('out').innerHTML = `<p class="none">${error ? esc(error) : used.length ? 'Choose a longer period to see earlier files.' : 'Every file you drop in will show up here.'}</p>`);
  }
  const routes = Object.keys(ROUTE).map(k => [k, rows.filter(r => r.route === k)]).filter(([, l]) => l.length), both = routes.length > 1;
  $('say').textContent = `${plural(files(rows), 'file', 'files')} read for ${priced(rows) ? money(cost(rows)) : cost(rows) >= 0.0095 ? 'at least ' + money(cost(rows)) : 'an unknown cost'}`;
  $('out').innerHTML = routes.map(([k, l]) => (both ? `<h2 class="way">${ROUTE[k]}</h2>` : '') + figures(l)).join('')
    + `<div class="pair"><section>${corrected(rows)}</section><section>${people(rows, both)}</section></div>` + everyFile(rows, both);
  $('foot').textContent = `Costs are estimates from list prices of ${prices.checked || 'an unknown date'}. OCR runs on this server and is counted as free.${priced(rows) ? '' : ' Some files used a model without a price. Add it to reader/prices.json.'}${both ? ' A file that was read both ways has two costs, and its corrections are counted for each way.' : ''}`;
  const again = focused && [...$('out').querySelectorAll('[data-k]')].find(x => x.dataset.k === focused);
  if (again) (again.querySelector('summary') || again).focus({ preventScroll: true });
}

async function load() {
  try { const d = await api('cost'); used = d.used; prices = d.prices; error = ''; } catch (e) { error = e.message; }
  paint();
}
// A press on a line, or on "Show all", opens or closes it.
$('out').addEventListener('click', e => {
  const k = e.target.closest('summary, button')?.closest('[data-k]').dataset.k;
  if (k === undefined) return;
  e.preventDefault(); opened.has(k) ? opened.delete(k) : opened.add(k); paint();
});
$('period').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { period = +b.dataset.d; paint(); } });
onLive(m => { if (['done', 'registry', 'hello'].includes(m.type)) load(); });
load();
