// Small files for the app, made after every price update (26 Dec, Tal: never the whole product list — only what the customer types or picks).
//   prices2/c/<category>.json            {v, n products, k: [[kind, how many], …], p: the first 48}
//   prices2/c/<category>-<kind>.json     {v, n, p: the first 48}          <kind> = fnv32 of its name
//   … .1.json, .2.json                   {p: the next 96 each}
//   prices2/qe/<n>.json                  the search files for typing in English (as q/ is for Hebrew)
//   prices2/bc/<n>.json                  {b: {barcode: product number}, r: {product number: its line}}   (scanning a barcode)
//   prices2/chains.json                  the chains and towns of prices/index.json (main), without the old prices
// cats.js and en.js are copies of the app's own files (repo salkal-app): copy them here when they change there.
const fs = require('fs'), path = require('path'), OUT = process.env.OUT || path.join(__dirname, '..', 'prices2');
const { CATS, CAT_MORE, catOf, kindOf } = new Function(fs.readFileSync(path.join(__dirname, 'cats.js'), 'utf8') + ';return { CATS, CAT_MORE, catOf, kindOf }')();
const FIRST = 48, NEXT = 96;
const fnv32 = s => { let h = 0x811c9dc5; for (const b of new TextEncoder().encode(s)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; } return h >>> 0; };
const D = JSON.parse(fs.readFileSync(path.join(OUT, 'items.json'), 'utf8')), rows = D.p, v = D.v;
if (!rows || rows.length < 20000) { console.error('items.json looks wrong: ' + (rows && rows.length)); process.exit(1); }
const fresh = d => { fs.rmSync(path.join(OUT, d), { recursive: true, force: true }); fs.mkdirSync(path.join(OUT, d), { recursive: true }); };
let files = 0; const put = (f, o) => { fs.writeFileSync(path.join(OUT, f), JSON.stringify(o)); files++; };
const pages = (f, list, more) => { put(f + '.json', { v, n: list.length, ...more, p: list.slice(0, FIRST) }); for (let i = FIRST, k = 1; i < list.length; i += NEXT, k++) put(f + '.' + k + '.json', { p: list.slice(i, i + NEXT) }); };
fresh('c'); const by = {}; rows.forEach(r => { const c = catOf(r[0], r[1]); if (c != null) (by[c] = by[c] || []).push(r); });
for (const k of [...CATS.map(c => c.k), ...CAT_MORE.map(x => x[1])]) {
  const c = CATS.find(x => x.k === k), list = (by[k] || []).sort((a, b) => (b[5] || 0) - (a[5] || 0)), kinds = new Map();
  if (c) list.forEach(r => { const x = kindOf(c, r[0]); if (x) (kinds.get(x[0]) || kinds.set(x[0], []).get(x[0])).push(r); });
  const names = c ? c.kinds.map(x => x[0]).filter(n => kinds.has(n)) : [];
  pages('c/' + k, list, { k: names.map(n => [n, kinds.get(n).length]) });
  names.forEach(n => pages('c/' + k + '-' + fnv32(n), kinds.get(n)));
}
console.log('categories: ' + files + ' files'); files = 0;
{ const by = new Map(rows.map(r => [r[2], r])), bc = Array.from({ length: 512 }, () => ({ b: {}, r: {} })); let n = 0;
  for (const f of fs.readdirSync(path.join(OUT, 'o'))) for (const [pid, opts] of Object.entries(JSON.parse(fs.readFileSync(path.join(OUT, 'o', f), 'utf8')).p)) { const row = by.get(+pid); if (row) opts.forEach(o => o[2].forEach(v => { if (!/^\d{7,14}$/.test(v)) return; const x = bc[fnv32(v) % 512]; x.b[v] = +pid; x.r[pid] = row; n++; })); }
  if (n < 20000) throw new Error('barcodes: ' + n); fresh('bc'); bc.forEach((x, k) => put('bc/' + k + '.json', x)); console.log('barcodes: ' + n); files = 0; }
if (process.env.INDEX) { const x = JSON.parse(fs.readFileSync(process.env.INDEX, 'utf8')), chains = {}; for (const [k, c] of Object.entries(x.chains)) { const { g, x: _, ...rest } = c; chains[k] = rest; }
  if (Object.keys(chains).length < 10 || !(x.cities || []).length) throw new Error('index.json looks wrong'); put('chains.json', { updated: x.updated, chains, cities: x.cities }); files = 0; }
// English: the names as the app itself shows them
try {
  const noop = () => {}, el = { observe: noop, setAttribute: noop, classList: { add: noop }, style: {} };
  const win = { addEventListener: noop }, doc = { documentElement: el, addEventListener: noop, createTreeWalker: noop, querySelectorAll: () => [], title: '' };
  new Function('window', 'document', 'navigator', 'MutationObserver', 'localStorage', 'location', fs.readFileSync(path.join(__dirname, 'en.js'), 'utf8'))(win, doc, {}, class { observe() {} }, { getItem: () => null }, {});
  const SKT = win.SKT, norm = t => String(t).toLowerCase().replace(/['’`".,()]/g, '').replace(/[-–/]/g, ' ').replace(/\s+/g, ' ').trim();
  const q = Array.from({ length: 512 }, () => []), deps = Object.fromEntries([['כלי מטבח', 17], ...CAT_MORE, ['איפור ובשמים', 24]].map(([n, d]) => [d, norm(SKT.tr(n))])); let en = 0;
  rows.forEach(r => { const n = norm(SKT.name(r[0]) || ''); if (n) en++; new Set((n + ' ' + (deps[r[1]] || '')).split(/[ &]+/).filter(Boolean).map(w => fnv32(w.slice(0, 2)) % 512)).forEach(k => q[k].push(r)); });
  if (en < rows.length * .5) throw new Error('only ' + en + ' English names');
  fresh('qe'); q.forEach((p, k) => put('qe/' + k + '.json', { v, p })); console.log('English: ' + en + ' names, ' + files + ' files');
} catch (e) { console.error('::warning::English files kept from last time: ' + e.message); }
