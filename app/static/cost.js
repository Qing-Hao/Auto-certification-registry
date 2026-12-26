import { $, api, byAlphabet, esc, onLive } from './shared.js';

const ROUTE = { gates: 'Jev + LLM', llm: 'LLM only' }, RESULT = { read: 'Read', help: 'Needs a person', block: 'Blocked' }, SHOWN = 200;
let used = [], prices = {}, period = 30, error = '';

const sum = v => v.reduce((a, b) => a + b, 0);
const median = v => { const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const secs = s => s === undefined ? '–' : (s < 0.095 ? s.toFixed(2) : s.toFixed(1)) + ' s';
// Single files cost fractions of a cent, so small amounts keep more digits.
const usd = v => v === null ? 'No price' : '$' + (v === 0 ? '0' : v < 0.01 ? v.toFixed(5) : v < 1 ? v.toFixed(3) : v.toFixed(2));
const total = rows => sum(rows.map(r => r.usd ?? 0));
const files = rows => new Set(rows.map(r => r.job)).size;
const saved = rows => rows.filter(r => r.corrected);
const share = (n, of) => of ? `${n} of ${of}` : '–';
const when = s => new Date(s).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const table = (id, title, note, head, rows) => `<section class="grp"><div class="strip"><h2 id="${id}">${title}</h2><span>${note}</span></div><div class="wide" tabindex="0" role="region" aria-labelledby="${id}"><table><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, n) => n ? `<td>${c}</td>` : `<th scope="row">${c}</th>`).join('')}</tr>`).join('')}</tbody></table></div></section>`;

function paint() {
  for (const b of $('period').children) b.setAttribute('aria-pressed', +b.dataset.d === period);
  if (error) return void ($('out').innerHTML = `<p class="none">${esc(error)}</p>`);
  const from = period ? Date.now() - period * 864e5 : 0, rows = used.filter(r => new Date(r.at) >= from);
  if (!rows.length) return void ($('out').innerHTML = `<p class="none">${used.length ? 'Nothing was read in this period.' : 'Nothing has been read yet. Every file you drop in will show up here.'}</p>`);

  const done = saved(rows), clean = done.filter(r => !r.corrected.length).length;
  const figure = (label, value) => `<div><dt>${label}</dt><dd>${value}</dd></div>`;
  const routes = Object.keys(ROUTE).map(k => [k, rows.filter(r => r.route === k)]).filter(([, l]) => l.length);
  const people = [...new Set(done.map(r => r.person))].sort(byAlphabet).map(who => [who, rows.filter(r => r.person === who)]), rest = rows.filter(r => !r.person);
  const wrong = Object.entries(done.flatMap(r => r.corrected).reduce((a, k) => ({ ...a, [k]: (a[k] || 0) + 1 }), {})).sort((a, b) => b[1] - a[1]);
  const personRow = (who, l) => [who, files(l), secs(median(l.map(r => r.times.total))), usd(total(l)), saved(l).length ? share(saved(l).filter(r => !r.corrected.length).length, saved(l).length) : 'Not saved'];

  $('out').innerHTML = `<dl class="time sums">${figure('Files read', files(rows))}${figure('Total cost', usd(total(rows)))}${figure('Typical time', secs(median(rows.map(r => r.times.total))))}${figure('Saved with no corrections', share(clean, done.length))}</dl>`
    + table('t1', 'By route', 'Same figures, split by how the file was read', ['Route', 'Times read', 'Typical time', 'Slowest', 'Cost', 'Cost per 1,000 files', 'Sent to the LLM', 'Saved with no corrections'],
      routes.map(([k, l]) => { const t = l.map(r => r.times.total), s = saved(l); return [ROUTE[k], l.length, secs(median(t)), secs(Math.max(...t)), usd(total(l)), l.some(r => r.usd === null) ? 'No price' : '$' + (total(l) / l.length * 1000).toFixed(2), share(l.filter(r => r.times.llm !== undefined).length, l.length), share(s.filter(r => !r.corrected.length).length, s.length)]; }))
    + (wrong.length ? table('t2', 'What people corrected', 'Most often first', ['Detail', 'Times corrected'], wrong) : '')
    + table('t3', 'By person', `${people.length} ${people.length === 1 ? 'person' : 'people'}`, ['Person', 'Files', 'Typical time', 'Cost', 'Saved with no corrections'], [...people.map(([w, l]) => personRow(esc(w), l)), ...(rest.length ? [personRow('Not added to the list', rest)] : [])])
    + table('t4', 'Every file', rows.length > SHOWN ? `Newest ${SHOWN} of ${rows.length}` : 'Newest first', ['When', 'File', 'Person', 'Route', 'Result', 'Time', 'Cost', 'Corrected', 'OCR', 'Jev', 'LLM', 'Tokens in / out'],
      rows.slice(0, SHOWN).map(r => [when(r.at), esc(r.file), esc(r.person) || '–', ROUTE[r.route] + (r.compared ? ' (compared)' : ''), RESULT[r.outcome] || esc(r.outcome), secs(r.times.total), usd(r.usd), !r.corrected ? 'Not saved' : r.corrected.length ? esc(r.corrected.join(', ')) : 'Nothing', secs(r.times.ocr), secs(r.times.jev), secs(r.times.llm), `${sum(r.calls.map(c => c[1][0])).toLocaleString('en')} / ${sum(r.calls.map(c => c[1][1])).toLocaleString('en')}`]));
  const unknown = rows.some(r => r.usd === null);
  $('foot').textContent = `Costs are estimates from list prices of ${prices.checked || 'an unknown date'}. OCR runs on this server and is counted as free. A file read both ways counts once under files, and once for each route in the corrections.${unknown ? ' Some files used a model without a price, so the totals are too low. Add it to reader/prices.json.' : ''}`;
}

async function load() {
  try { const d = await api('cost'); used = d.used; prices = d.prices; error = ''; } catch (e) { error = e.message; }
  paint();
}
$('period').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { period = +b.dataset.d; paint(); } });
onLive(m => { if (['done', 'registry', 'hello'].includes(m.type)) load(); });
load();
