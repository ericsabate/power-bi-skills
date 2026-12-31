"""Checks whether a Power BI semantic model is ready for Copilot, data agents and other AI tools, and fixes the safe parts.

  python ai_ready.py audit    <project or .SemanticModel folder> [--report audit.md]
  python ai_ready.py fix      <project or .SemanticModel folder>            hides keys, stops accidental sums
  python ai_ready.py todo     <project or .SemanticModel folder> <file.csv>  lists what still needs a description
  python ai_ready.py describe <project or .SemanticModel folder> <file.csv>  writes the descriptions into the model

Works on the TMDL files of a PBIP project, without Power BI Desktop. Close the project in Desktop before fix and describe.
The score is a yardstick of this script, not a Microsoft metric. Python 3.9+, no extra packages.
"""
import argparse, csv, pathlib, re, sys
NAME = r"(?:'((?:[^']|'')+)'|([^\s=]+))"; NUM = {'int64', 'double', 'decimal'}
LIMIT = 200   # Copilot reads the first 200 characters of a description
PAGE = 10000  # and this is the limit of its AI instructions
TEXT = re.compile(r'"[^"]*[A-Za-z]{3}|\bFORMAT\s*\(|\b(?:CONCATENATEX|SELECTEDVALUE|USERCULTURE|UNICHAR)\b|#[0-9A-Fa-f]{6}|&\s*"|"\s*&', re.I)   # a measure that gives words, a colour or a picture needs no number format
MONTH = 'january february march april may june july august september october november december jan feb mar apr jun jul aug sep oct nov dec enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre ene abr ago dic'.split()
class Obj:
    def __init__(self, kind, name, table, file, line, desc): self.kind, self.name, self.table, self.file, self.line, self.desc, self.p, self.body = kind, name, table, file, line, desc, {}, []
    def __str__(self): return self.name if self.kind == 'table' else f'{self.table}[{self.name}]'
def model_of(path):
    path = pathlib.Path(path)
    d = [path / 'definition'] if (path / 'definition/tables').is_dir() else [m / 'definition' for m in path.glob('*.SemanticModel') if (m / 'definition/tables').is_dir()]
    if len(d) != 1: sys.exit(f'{path}: expected one semantic model saved as TMDL (folder definition/tables), found {len(d)}.')
    return d[0]
def read(d):
    objs, rels = [], []
    for f in sorted((d / 'tables').glob('*.tmdl')):
        desc, cur, table = [], None, None
        for n, line in enumerate(f.read_text(encoding='utf-8-sig').splitlines(), 1):
            s = line.strip(); ind = len(line) - len(line.lstrip('\t'))
            if s.startswith('///'): desc.append(s[3:].strip()); continue
            m = re.match(rf'(table|measure|column) {NAME}(.*)$', s) if ind <= 1 else None
            if m:
                name = (m[2] or m[3]).replace("''", "'"); table = name if m[1] == 'table' else table
                cur = Obj(m[1], name, table, f, n, ' '.join(desc)); objs.append(cur)
                if m[1] == 'column' and m[4].strip().startswith('='): cur.p['calculated'] = True
                if m[1] == 'measure': cur.p['formula'] = m[4].strip().lstrip('=').strip()
            elif s and ind == 1 and re.match(r'(partition|hierarchy|calculationGroup|annotation)\b', s): cur = objs_table(objs, table) if s.startswith('calculationGroup') else None; cur and cur.p.update(calculationGroup=True)
            elif cur and s:
                k = re.match(r'([A-Za-z]+)(?::\s*(.*))?$', s) or re.match(r'(formatStringDefinition)\s*=\s*(.*)$', s)
                if k and ind == {'table': 1}.get(cur.kind, 2): cur.p[k[1]] = k[2] if k[2] is not None else True
                cur.body.append(s)
            if s: desc = []
    r = d / 'relationships.tmdl'
    if r.exists():
        for b in re.split(r'(?m)^relationship ', r.read_text(encoding='utf-8-sig'))[1:]:
            e = {k: v.strip() for k, v in re.findall(r'(?m)^\t(\w+): (.*)$', b)}
            col = lambda t: tuple(re.sub(r"^'|'$", '', x).replace("''", "'") for x in re.match(r"('(?:[^']|'')+'|[^.]+)\.(.+)$", t).groups())
            rels.append({**e, 'from': col(e['fromColumn']), 'to': col(e['toColumn'])})
    return objs, rels
def objs_table(objs, t): return next(o for o in objs if o.kind == 'table' and o.name == t)
def wordy(objs):
    """Measures that give words, a colour or a picture: by what they join, by the column they take or by the measure they repeat."""
    words = {(o.table.lower(), o.name.lower()) for o in objs if o.kind == 'column' and o.p.get('dataType') == 'string'}; out = set()
    dax = {o.name.lower(): re.sub(r'(?m)(//|--).*$', '', o.p.get('formula', '') + '\n' + '\n'.join(o.body)) for o in objs if o.kind == 'measure'}
    for _ in range(3):
        for n, x in dax.items():
            takes = re.search(r"(?i)\b(?:MAX|MIN|FIRSTNONBLANKVALUE)\s*\(\s*(?:'([^']+)'|(\w+))\[([^\]]+)\]\s*\)", x); repeats = re.search(r'(?i)(?:^\s*|\bRETURN\s*|\bCALCULATE\s*\(\s*)\[([^\]]+)\]', x)
            if TEXT.search(x) or takes and ((takes[1] or takes[2]).lower(), takes[3].lower()) in words or repeats and repeats[1].lower() in out: out.add(n)
    return out
def checks(d):
    objs, rels = read(d); hidden = {o.name for o in objs if o.kind == 'table' and 'isHidden' in o.p}
    auto = [o for o in objs if o.kind == 'table' and re.match(r'(LocalDateTable|DateTableTemplate)_', o.name)]; skip = hidden | {o.name for o in auto}
    vis = [o for o in objs if 'isHidden' not in o.p and o.table not in skip]; T, C, M = ([o for o in vis if o.kind == k] for k in ('table', 'column', 'measure'))
    keys = {r[s] for r in rels for s in ('from', 'to')}; dates = {o.table for o in objs if o.kind == 'column' and (o.p.get('dataType') == 'dateTime') and o.table not in skip}
    # a readable text on the 'one' side, such as Country, is what people pick in a slicer: it stays visible
    readable = {(o.table, o.name) for o in objs if o.kind == 'column' and o.p.get('dataType') == 'string' and not re.search(r'(?i)(key|id|code|sk|clave|codigo|código)$', o.name)} - {r['from'] for r in rels}
    keys -= readable
    names = {}; [names.setdefault(c.name.lower(), []).append(c) for c in C]
    good = lambda o: len(o.desc) >= 12 and o.desc.strip('. ').lower() != o.name.lower()
    marked = [o for o in objs if o.kind == 'table' and o.p.get('dataCategory') == 'Time'] or [o for o in objs if o.kind == 'column' and 'isKey' in o.p and o.p.get('dataType') == 'dateTime']
    ins = d.parent / 'Copilot/Instructions/instructions.md'; words = len(ins.read_text(encoding='utf-8-sig').strip()) if ins.exists() else 0
    spread = [t for t in T if sum(bool(re.search(r'(?i)\b(' + '|'.join(MONTH) + r'|(19|20)\d\d)\b', c.name)) and c.p.get('dataType') in NUM for c in objs if c.kind == 'column' and c.table == t.name) >= 3]
    order = [c for c in C if c.p.get('dataType') == 'string' and re.fullmatch(r'(?i)(month|weekday|day|mes|d[ií]a)( ?(name|of (the )?(week|year)|short|corto|de la semana|nombre))?', c.name)]; main = [t for t in T if t.name in {r['to'][0] for r in rels} and t.p.get('dataCategory') != 'Time' and sum(c.table == t.name and c.p.get('dataType') == 'string' for c in C) > 1]
    items = [c for c in C if objs_table(objs, c.table).p.get('calculationGroup') and c.p.get('dataType') == 'string']
    named = {m.name.lower() for m in M}; text = wordy(objs)
    R = [  # weight, title, items checked, items that fail, why it matters
     (20, 'Measures with a description', M, [o for o in M if not good(o)], 'An AI chooses between measures by name and description.'),
     (12, 'Columns with a description', C, [o for o in C if not good(o)], 'It tells the AI what a value means and when to filter by it.'),
     (6, 'Tables with a description', T, [o for o in T if not good(o)], 'One line about what a row is avoids wrong counts.'),
     (6, f'Descriptions within {LIMIT} characters', [o for o in vis if o.desc], [o for o in vis if len(o.desc) > LIMIT], f'Copilot reads the first {LIMIT} characters. Put the meaning first.'),
     (12, 'Numbers that can be added up by accident', [o for o in C if o.p.get('dataType') in NUM], [o for o in C if o.p.get('dataType') in NUM and o.p.get('summarizeBy', 'sum') != 'none'], 'A visible column with a default sum competes with your measures. Hide it or set summarizeBy: none.'),
     (10, 'Relationship keys hidden', [o for o in objs if o.kind == 'column' and (o.table, o.name) in keys and o.p.get('dataType') != 'dateTime' and o.table not in skip], [o for o in C if (o.table, o.name) in keys and o.p.get('dataType') != 'dateTime'], 'Keys are not something people ask about.'),
     (8, 'Names people would use', C + M, [o for o in C + M if '_' in o.name or len(o.name) <= 2 or re.search(r'[a-z][A-Z]', o.name) or re.match(r'(dim|fact|fct|tbl)', o.name, re.I)], 'Questions arrive in plain words. Match them.'),
     (6, 'One meaning per name', C + M, [o for n, l in names.items() if len(l) > 1 for o in l] + [o for o in C if o.name.lower() in named], 'With two fields of the same name, the AI has to guess.'),
     (6, 'Measures with a format', [m for m in M if m.p.get('dataCategory') != 'ImageUrl'], [m for m in M if 'formatString' not in m.p and 'formatStringDefinition' not in m.p and m.p.get('dataCategory') != 'ImageUrl' and m.name.lower() not in text], 'The answer shows the unit you chose.'),
     (6, 'A marked date table', ['model'] if dates else [], [] if marked or not dates else ['model: no table is marked as the date table'], 'Year to date and last year need it.'),
     (4, 'Relationships in one direction', rels, [f"{r['fromColumn']} - {r['toColumn']}" for r in rels if r.get('crossFilteringBehavior') == 'bothDirections' or r.get('toCardinality') == 'many'], 'Two-way or many-to-many filters give answers that are hard to explain.'),
     (4, 'Months and years are not columns', T, spread, 'A column for each month or year cannot be filtered by date. Unpivot them in Power Query.'),
     (3, 'Main tables with a row label', main, [t for t in main if not any(c.table == t.name and 'isDefaultLabel' in c.p for c in objs if c.kind == 'column')], 'It says which column names each row: the customer, and not the street. Model view > Properties > Row label.'),
     (3, 'Months and weekdays in their order', order, [c for c in order if 'sortByColumn' not in c.p], 'Without Sort by column, April comes first.'),
     (3, 'Calculation groups explained', items, [c for c in items if len(c.desc) < 40], 'Copilot does not see the calculation items. List them in the description of the column.'),
     (4, 'AI instructions', ['model'], [] if 80 < words <= PAGE else [f'model: the instructions have {words:,} characters and the limit is {PAGE:,}'] if words > PAGE else ['model: no instructions found. Write them in Desktop: Prep data for AI > AI instructions'], 'The place for the words your company uses.')]
    if auto: R.append((4, 'Automatic date tables off', auto, auto, 'They fill the model with hidden copies. Options > Data load > Auto date/time.'))
    return R, objs, rels, keys
def score(R):
    use = [r for r in R if r[2]]; return round(100 * sum(w * (1 - min(1, len({str(x) for x in bad}) / len({str(x) for x in al}))) for w, _, al, bad, _ in use) / sum(r[0] for r in use))
def where(o, d): return f'{o} ({o.file.relative_to(d.parent).as_posix()}:{o.line})' if isinstance(o, Obj) else str(o)
def audit(d, out=None):
    R, objs, *_ = checks(d); s = score(R); L = [f'# AI readiness: {d.parent.name.replace(".SemanticModel", "")}', '', f'**Score: {s} of 100**', '', '| Check | Ready | Weight |', '| --- | --- | --- |']
    for w, t, al, bad, _ in R: L.append(f'| {t} | {len(al) - len({str(b) for b in bad})} of {len(al)} | {w} |' if al else f'| {t} | nothing to check | {w} |')
    for w, t, al, bad, why in sorted(R, key=lambda r: -r[0]):
        if bad: L += ['', f'## {t}', why, ''] + [f'- {where(b, d)}' for b in list(dict.fromkeys(bad))[:40]] + ([f'- and {len(bad) - 40} more'] if len(bad) > 40 else [])
    text = '\n'.join(L) + '\n'
    if out: pathlib.Path(out).write_text(text, encoding='utf8'); print(f'score {s} of 100, report in {out}')
    else: print(text)
    return s
def edit(d, change):
    """change: {(file, line number): function(lines, index)}. Edits from the bottom up so line numbers stay valid."""
    by = {}
    for (f, n), fn in change.items(): by.setdefault(f, []).append((n, fn))
    for f, l in by.items():
        raw = f.read_bytes(); nl = '\r\n' if b'\r\n' in raw else '\n'; ls = raw.decode('utf-8-sig').replace('\r\n', '\n').split('\n')
        for n, fn in sorted(l, key=lambda x: -x[0]): fn(ls, n - 1)
        f.write_bytes(nl.join(ls).encode('utf8'))
def fix(d):
    _, objs, rels, keys = checks(d); ch, done = {}, []
    for o in objs:
        if o.kind != 'column': continue
        hide = (o.table, o.name) in keys and 'isHidden' not in o.p and o.p.get('dataType') != 'dateTime'
        summ = o.p.get('dataType') in NUM and o.p.get('summarizeBy', 'sum') != 'none'
        if hide or summ:
            def fn(ls, i, hide=hide, summ=summ):
                j = i + 1
                while j < len(ls) and (ls[j].startswith('\t\t') or not ls[j].strip()) and not ls[j].startswith('\tcolumn'): j += 1
                block = ls[i + 1:j]
                if summ:
                    k = next((x for x, l in enumerate(block) if l.strip().startswith('summarizeBy:')), None)
                    if k is None: block.insert(next((x + 1 for x, l in enumerate(block) if l.strip().startswith('dataType:')), 0), '\t\tsummarizeBy: none')
                    else: block[k] = '\t\tsummarizeBy: none'
                if hide: block.insert(next((x + 1 for x, l in enumerate(block) if l.strip().startswith('dataType:')), 0), '\t\tisHidden')
                ls[i + 1:j] = block
            ch[(o.file, o.line)] = fn; done.append(f'{o}: ' + ' and '.join((['hidden'] if hide else []) + (['no automatic sum'] if summ else [])))
    edit(d, ch); print('\n'.join(done) or 'nothing to fix'); print(f'\n{len(done)} columns changed')
def todo(d, out):
    R, objs, *_ = checks(d); need = list(dict.fromkeys(o for r in R[:4] for o in r[3]))
    with open(out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f); w.writerow(['kind', 'table', 'name', 'description', 'current', 'definition'])
        for o in need: w.writerow([o.kind, o.table, o.name, '', o.desc, ' '.join(o.body)[:300] if o.kind == 'measure' else o.p.get('dataType', '')])
    print(f'{len(need)} objects need a description: {out}')
def describe(d, src):
    objs, _ = read(d); at = {(o.kind, o.table, o.name): o for o in objs}; ch, bad = {}, []
    with open(src, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            t = ' '.join(r['description'].split())
            if not t: continue
            o = at.get((r['kind'], r['table'], r['name']))
            if not o: bad.append(f"not in the model: {r['table']}[{r['name']}]"); continue
            if len(t) > LIMIT: bad.append(f'{o}: {len(t)} characters, the limit is {LIMIT}'); continue
            def fn(ls, i, t=t):
                j = i
                while j > 0 and ls[j - 1].strip().startswith('///'): j -= 1
                ls[j:i] = ['\t' * (len(ls[i]) - len(ls[i].lstrip('\t'))) + '/// ' + t]
            ch[(o.file, o.line)] = fn
    edit(d, ch); print(f'{len(ch)} descriptions written'); [print('  skipped, ' + b) for b in bad]; return 1 if bad else 0
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('command', choices=['audit', 'fix', 'todo', 'describe']); ap.add_argument('model'); ap.add_argument('csv', nargs='?'); ap.add_argument('--report')
    a = ap.parse_args(); d = model_of(a.model)
    if a.command in ('todo', 'describe') and not a.csv: ap.error('this command needs a CSV file')
    if a.command == 'audit': audit(d, a.report)
    elif a.command == 'fix': fix(d)
    elif a.command == 'todo': todo(d, a.csv)
    else: sys.exit(describe(d, a.csv))
if __name__ == '__main__': main()
