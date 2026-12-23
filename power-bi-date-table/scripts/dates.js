#!/usr/bin/env node
// Adds a date table and time measures to a Power BI project (PBIP, model in TMDL). Node 18 or later, no packages.
// The code comes from the same files as https://ericsabate.com/power-bi-date-table-generator.html (calendar.js and timing.js).
const fs = require('fs'), path = require('path'), vm = require('vm'), crypto = require('crypto');
const HELP = `Usage
  node dates.js inspect  "<project folder>"
  node dates.js calendar "<project folder>" [--names es] [--land ES] [--fiscal 7] [--week 1|7] [--from 2023] [--to 2027] [--table Name] [--code dax|m] [--link "Sales.Date"] [--dry]
  node dates.js measures "<project folder>" --of "Sales,Orders" [--want ytd,ly,yly] [--date "Date.Date"] [--fact "Sales.Date"] [--home Sales] [--names es] [--fiscal 7] [--format n|d|e|u] [--dry]
  --land    ES, CT (Catalonia), UK, PT, FR, DE, US, MX, CO, CL, BR. Without it there are no holidays, only weekends
  --names   language of the names: en, es, ca, pt, fr, de for the table; en, es, pt for the measures
  --to      without it, the table always reaches the end of next year
  --link    date column of your data, Table.Column. Repeat it for more than one
  --want    mtd qtd ytd run ly dly ply yly pyly wly pm ppm r12 a3
  --format  n 1,234 · d 1,234.56 · e 1,234 € · u $1,234
  --dry     says what it would do and writes nothing`;
const stop = m => { console.error('STOP: ' + m); process.exit(1) };
const [, , cmd, root, ...rest] = process.argv; if (!['inspect', 'calendar', 'measures'].includes(cmd) || !root) { console.log(HELP); process.exit(cmd === '--help' ? 0 : 1) }
const KNOWN = { calendar: 'names land fiscal week from to table code link dry', measures: 'of want date fact home names fiscal format dry', inspect: '' }[cmd].split(' '), a = { link: [] };
for (let i = 0; i < rest.length; i++) { const k = rest[i].replace(/^--/, ''); if (!rest[i].startsWith('--') || !KNOWN.includes(k)) stop(`I don't know ${rest[i]}. Use --help`); if (k === 'dry') { a.dry = 1; continue } const v = rest[++i]; if (v === undefined || v.startsWith('--')) stop(`--${k} needs a value`); k === 'link' ? a.link.push(v) : a[k] = v }

// ---------- the project ----------
const find = d => { if (!fs.existsSync(d)) stop('no such folder: ' + d); if (path.basename(d) === 'definition') return [d]; const o = []; for (const e of fs.readdirSync(d, { withFileTypes: true })) if (e.isDirectory()) { const p = path.join(d, e.name, 'definition'); if (e.name.endsWith('.SemanticModel') && fs.existsSync(path.join(p, 'model.tmdl'))) o.push(p); else if (e.name === 'definition' && fs.existsSync(path.join(d, 'definition', 'model.tmdl'))) o.push(p.replace(/[\\/]definition$/, '')) } return o };
const defs = find(path.resolve(root)); if (!defs.length) stop('there is no semantic model in TMDL here. In Power BI Desktop: File > Save as > Power BI project'); if (defs.length > 1) stop('there are several models here. Give me the folder of one:\n  ' + defs.join('\n  '));
const def = defs[0], read = f => fs.readFileSync(f, 'utf8'), un = s => (s = s.trim()).startsWith("'") ? s.slice(1, -1).replace(/''/g, "'") : s, NAME = `('(?:[^']|'')+'|[^\\s=.:]+)`, q = s => /^[\p{L}_][\p{L}\p{N}_]*$/u.test(s) ? s : `'${s.replace(/'/g, "''")}'`;
const same = (x, y) => x.localeCompare(y, undefined, { sensitivity: 'accent' }) === 0;
const tables = fs.readdirSync(path.join(def, 'tables')).filter(f => f.endsWith('.tmdl')).map(f => { const file = path.join(def, 'tables', f), t = read(file).replace(/^\uFEFF/, ''), lines = t.split(/\r?\n/), T = { file, name: un((t.match(new RegExp('^table ' + NAME, 'm')) || [, f.slice(0, -5)])[1]), time: /^\tdataCategory: Time\s*$/m.test(t), hidden: /^\tisHidden\s*$/m.test(t), cols: [], measures: [] }; let c;
  for (const l of lines) { let m; if ((m = l.match(new RegExp('^\\tcolumn ' + NAME)))) T.cols.push(c = { n: un(m[1]) }); else if ((m = l.match(new RegExp('^\\tmeasure ' + NAME)))) { T.measures.push(un(m[1])); c = null } else if (/^\t\S/.test(l)) c = null; else if (c && (m = l.match(/^\t\tdataType: (\w+)/))) c.type = m[1]; else if (c && /^\t\tisKey\s*$/.test(l)) c.key = 1 } return T });
const relFile = path.join(def, 'relationships.tmdl'), rels = (fs.existsSync(relFile) ? read(relFile) : '').split(/^relationship /m).slice(1).map(r => { const g = k => { const m = r.match(new RegExp(`^\\t${k}Column: ${NAME}\\.${NAME}`, 'm')); return m && { t: un(m[1]), c: un(m[2]) } }; return { from: g('from'), to: g('to'), off: /^\tisActive: false/m.test(r) } }).filter(r => r.from && r.to);
const auto = t => /^(LocalDateTable|DateTableTemplate)_/.test(t.name), mine = tables.filter(t => !auto(t)), isDate = c => /^date/i.test(c.type || '');
const col = (s, what) => { const m = s.match(/^\s*(?:'((?:[^']|'')+)'|([^.\[]+))\s*(?:\.\s*'?(.+?)'?|\[(.+)\])\s*$/); if (!m) stop(`${what}: write it as Table.Column, not "${s}"`); const t = (m[1] || m[2]).replace(/''/g, "'").trim(), c = (m[3] || m[4]).trim(), T = mine.find(x => same(x.name, t)); if (!T) stop(`${what}: there is no table "${t}"`); const C = T.cols.find(x => same(x.n, c)); if (!C) stop(`${what}: "${T.name}" has no column "${c}". It has: ${T.cols.map(x => x.n).join(', ')}`); return { t: T.name, c: C.n, type: C.type } };
const dateTable = mine.find(t => t.time), keyOf = t => { const k = t.cols.find(c => c.key) || t.cols.find(isDate); return k && { t: t.name, c: k.n } };
const write = (f, t) => { if (a.dry) return console.log('would write ' + path.relative(def, f)); const old = fs.existsSync(f) ? read(f) : '', nl = /\r\n/.test(old || read(path.join(def, 'model.tmdl'))) ? '\r\n' : '\n'; fs.writeFileSync(f, t.replace(/\r?\n/g, nl)); console.log('wrote ' + path.relative(def, f)) };
const num = (k, lo, hi, d) => { if (a[k] === undefined) return d; const n = +a[k]; if (!Number.isInteger(n) || n < lo || n > hi) stop(`--${k} goes from ${lo} to ${hi}`); return n };
const engine = (f, lang) => { const w = {}; try { vm.runInNewContext(read(path.join(__dirname, f)), { window: w, document: { documentElement: { lang }, querySelector: () => null, querySelectorAll: () => [] }, addEventListener() { }, URLSearchParams }) } catch (e) { if (!w.calendarOf && !w.timing) throw e } return w };

if (cmd === 'inspect') {
  console.log('Date table: ' + (dateTable ? `${dateTable.name} (${(keyOf(dateTable) || {}).c})` : 'none is marked'));
  const n = tables.filter(auto).length; if (n) console.log(`Hidden automatic date tables: ${n}. Turn them off in Options > Data load > Auto date/time once the new one works`);
  console.log('Date columns:'); for (const t of mine) for (const c of t.cols.filter(isDate)) { if (t === dateTable) continue; const r = rels.find(r => r.from.t === t.name && r.from.c === c.n && !/^LocalDateTable_/.test(r.to.t)); console.log(`  ${t.name}.${c.n}` + (r ? ` -> ${r.to.t}.${r.to.c}${r.off ? ' (not active)' : ''}` : ' (no relationship)')) }
  console.log('Measures:'); for (const t of mine) if (t.measures.length) console.log(`  ${t.name}: ${t.measures.join(', ')}`);
}

if (cmd === 'calendar') {
  const names = a.names || 'en', land = a.land || ''; if (!['en', 'es', 'ca', 'pt', 'fr', 'de'].includes(names)) stop('--names is one of en, es, ca, pt, fr, de'); if (!['', 'ES', 'CT', 'UK', 'PT', 'FR', 'DE', 'US', 'MX', 'CO', 'CL', 'BR'].includes(land)) stop('--land is one of ES, CT, UK, PT, FR, DE, US, MX, CO, CL, BR'); if (a.code && !['dax', 'm'].includes(a.code)) stop('--code is dax or m'); if (a.week && !['1', '7'].includes(a.week)) stop('--week is 1 (Monday) or 7 (Sunday)');
  if (dateTable) stop(`the model already has a date table: ${dateTable.name}. Two of them confuse everybody. Use that one, or let the person remove it first`);
  const y = new Date().getFullYear(), from = num('from', 1990, 2090, y - 3), to = num('to', from, 2100, y + 1), fiscal = num('fiscal', 1, 12, 1), links = a.link.map(s => col(s, '--link'));
  const set = { names, land, from, to, grow: a.to ? 0 : 1, fiscal, fy: fiscal > 1 ? 1 : 0, week: +(a.week || 1), wd: 1, wk: 1, rel: 1, own: '' }; if (a.table) { if (/[\\/:*?"<>|\[\]\r\n]/.test(a.table)) stop('that table name has signs that a file cannot have'); set.table = a.table }
  const r = engine('calendar.js', names === 'es' ? 'es' : 'en').calendarOf(set), text = r[a.code || 'dax'], name = un(text.match(new RegExp('^table ' + NAME, 'm'))[1]), c = r.names[0];
  if (mine.some(t => same(t.name, name))) stop(`there is already a table called ${name}. Choose another with --table`);
  for (const l of links) { if (!isDate(l)) stop(`${l.t}.${l.c} is ${l.type || 'not a date'}. Change it to Date in Power Query first`); const old = rels.find(x => x.from.t === l.t && x.from.c === l.c && !/^LocalDateTable_/.test(x.to.t)); if (old) stop(`${l.t}.${l.c} already goes to ${old.to.t}.${old.to.c}`) }
  write(path.join(def, 'tables', name + '.tmdl'), text.trimEnd() + '\n');
  const model = path.join(def, 'model.tmdl'), m = read(model).replace(/\r\n/g, '\n'), refs = [...m.matchAll(/^ref table .*$/gm)], add = `ref table ${q(name)}`; let out = m.trimEnd() + `\n\n${add}\n`; if (refs.length) { const z = refs[refs.length - 1]; out = m.slice(0, z.index + z[0].length) + '\n' + add + m.slice(z.index + z[0].length) } write(model, out);
  const used = new Set(rels.filter(x => !x.off && !/^LocalDateTable_/.test(x.to.t)).filter(x => mine.some(t => t.time && t.name === x.to.t)).map(x => x.from.t)), seen = new Set(used);
  if (links.length) write(relFile, (fs.existsSync(relFile) ? read(relFile).replace(/\r\n/g, '\n').trimEnd() + '\n\n' : '') + links.map(l => { const off = seen.has(l.t); seen.add(l.t); if (off) console.log(`note: ${l.t} has two dates. ${l.t}.${l.c} stays inactive: use USERELATIONSHIP in the measures that need it`); return `relationship ${crypto.randomUUID()}\n${off ? '\tisActive: false\n' : ''}\tfromColumn: ${q(l.t)}.${q(l.c)}\n\ttoColumn: ${q(name)}.${q(c)}\n` }).join('\n'));
  console.log(`${name}: ${from} to ${a.to ? to : 'the end of next year'}, ${r.names.length} columns, marked as a date table. Columns: ${r.names.join(', ')}`); if (!links.length) console.log('next: join it to your data with --link, or in Desktop'); }

if (cmd === 'measures') {
  const names = a.names || 'en', E = engine('timing.js', names === 'es' ? 'es' : 'en').timing, all = mine.flatMap(t => t.measures.map(n => ({ n, t: t.name })));
  if (!['en', 'es', 'pt'].includes(names)) stop('--names is one of en, es, pt'); if (!a.of) stop('--of needs one or more measures'); if (a.format && !['n', 'd', 'e', 'u'].includes(a.format)) stop('--format is n, d, e or u');
  const of = a.of.split(',').map(s => s.trim().replace(/^\[|\]$/g, '')).filter(Boolean).map(s => all.find(m => same(m.n, s)) || stop(`there is no measure "${s}". There are: ${all.map(m => m.n).join(', ')}`));
  const want = (a.want || 'ytd,ly,yly,pyly,r12').split(/[,. ]+/).filter(Boolean), odd = want.filter(k => !E.ALL.includes(k)); if (odd.length) stop(`I don't know ${odd.join(', ')}. There are: ${E.ALL.join(' ')}`);
  const date = a.date ? col(a.date, '--date') : dateTable && keyOf(dateTable); if (!date) stop('no table is marked as a date table. Make one with "calendar", or give me --date Table.Column');
  const guess = rels.filter(r => !r.off && r.to.t === date.t).map(r => r.from), fact = a.fact === 'none' ? null : a.fact ? col(a.fact, '--fact') : guess.length === 1 ? guess[0] : guess.length ? stop(`several tables have dates: ${guess.map(g => g.t + '.' + g.c).join(', ')}. Say which one tells the last day with data: --fact Table.Column, or --fact none`) : null;
  const home = a.home ? mine.find(t => same(t.name, a.home)) || stop(`there is no table "${a.home}"`) : mine.find(t => t.name === of[0].t);
  const o = { measures: of.map(m => m.n), date: { t: date.t, c: date.c }, fact: fact && { t: fact.t, c: fact.c }, home: home.name, fiscal: num('fiscal', 1, 12, 1), names, format: a.format || 'n', want }, src = E.tmdl(o).split('\n'), i = src.findIndex(l => l.startsWith('\tref table ')), blocks = src.slice(i + 1).map(l => l.replace(/^\t/, '')).join('\n').trim().split(/\n\n(?=\t?\/\/\/)/).map(b => '\t' + b.trim()), keep = [], skip = [];
  for (const b of blocks) { const n = un(b.match(new RegExp('^\\tmeasure ' + NAME, 'm'))[1]); (all.some(m => same(m.n, n)) ? skip : keep).push([n, b]) }
  if (skip.length) console.log('already there, not touched: ' + skip.map(x => x[0]).join(', ')); if (!keep.length) { console.log('nothing to add'); process.exit(0) }
  const L = read(home.file).replace(/\r\n/g, '\n').split('\n'); let at = L.findIndex(l => /^\t(measure|column|hierarchy|partition|calculationGroup|annotation|changedProperty)\b/.test(l)); if (at < 0) at = L.length; while (at > 0 && /^\t\/\/\//.test(L[at - 1])) at--;
  write(home.file, [...L.slice(0, at), ...keep.map(x => x[1]).join('\n\n').split('\n'), '', ...L.slice(at)].join('\n'));
  console.log(`${keep.length} measures in ${home.name}: ${keep.map(x => x[0]).join(', ')}`); console.log(fact ? `they stop at the last day of ${fact.t}.${fact.c}` : 'they do not know the last day with data, so an open month is compared with a whole one');
}
