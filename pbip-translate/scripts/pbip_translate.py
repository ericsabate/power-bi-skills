"""Translates the texts a reader sees in a Power BI project (PBIP), without renaming tables, columns or measures.

  python pbip_translate.py extract <project folder> <texts.csv>
  python pbip_translate.py apply   <project folder> <texts.csv> <new folder> [--culture es-ES] [--name "New name"]

The CSV has one row per text and context. Fill the column 'translation'; an empty cell keeps the original.
  label        titles, headers, buttons, page names, text boxes, texts inside SVG images
  data         values used by the model: DAX text, Power Query lists and tables, saved slicer selections
  description  descriptions of tables, columns and measures
  format       format strings of measures
The original project is never changed. Python 3.9+, no extra packages.
"""
import argparse, csv, json, pathlib, re, sys, uuid
LETTERS = re.compile(r'[^\W\d_]{2}'); LIT = re.compile(r'#"(?:[^"]|"")*"|"((?:[^"]|"")*)"')
SVG = re.compile(r'(?<=>)([^<>]*)(?=<)')
LABELS = {'text', 'altText', 'tooltip', 'titleText', 'legendTitle', 'axisTitle', 'label', 'displayName'}   # formatting properties that hold visible words
def words(s): return bool(LETTERS.search(s))

class Texts:
    """Collects texts, or replaces them when it has translations."""
    def __init__(self, new=None): self.new, self.seen, self.used = new, {}, set()
    def __call__(self, kind, text, where):
        core = text.strip()
        if not words(core): return text
        self.seen.setdefault((kind, core), []).append(where)
        t = (self.new or {}).get((kind, core))
        if not t: return text
        self.used.add((kind, core)); return t if t != t.strip() else text.replace(core, t, 1)
    def exact(self, kind, text, where):
        self.seen.setdefault((kind, text), []).append(where); t = (self.new or {}).get((kind, text))
        if t: self.used.add((kind, text))
        return t or text

def svg_text(s, tr, where):
    s = SVG.sub(lambda m: tr('label', m[1].replace('&amp;', '&'), where).replace('&', '&amp;') if words(m[1]) else m[0], s)
    return s
def dax_literal(s, tr, where):
    """A text inside DAX. SVG pieces are split, so only the words between tags are touched."""
    if re.search(r'[€$£¥]', s) and re.search(r'[#0]', s) and not re.search(r'[^\W\d_]{3}', s): return tr.exact('format', s, where)
    if '<' not in s and '>' not in s:
        if s.startswith(('@', 'data:', 'http')) or re.search(r"[\w-]+='|[\w-]+=$|^[a-z]{2}-[A-Z]{2}$|^[dmyhs /.:-]+$", s) or re.fullmatch(r'[#%]?\w*[0-9A-Fa-f]{6}', s) or re.fullmatch(r'[MLHVZmlhvz0-9 .,-]+', s): return s
        return tr('data', s, where)
    head = re.match(r'([^<>]*)(?=</text>)', s)
    if head and words(head[1]): s = tr('data', head[1], where) + s[head.end():]
    s = SVG.sub(lambda m: tr('data', m[1], where) if words(m[1]) else m[0], s)
    tail = re.search(r'(?:<text[^<>]*|^[^<>]*)>([^<>]*)$', s)   # the tag may start in the piece before
    if tail and words(tail[1]): s = s[:tail.start(1)] + tr('data', tail[1], where)
    return s
def quoted(line, f):
    """Changes the texts of a line. In Power Query #"Name" is a name, not a text: it stays."""
    return LIT.sub(lambda m: m[0] if m[1] is None else '"' + f(m[1].replace('""', '"')).replace('"', '""') + '"', line)

def tmdl(path, src, tr):
    """Descriptions, calculation items, DAX texts, Power Query values. Object names stay as they are."""
    out, table, mode, base = [], path.stem, None, 0
    columns = set(re.findall(r"^\tcolumn (?:'([^']+)'|([^\s=]+))", src, re.M)); columns = {a or b for a, b in columns}
    columns |= set(re.findall(r'(?m)^\t\tsourceColumn: \[?([^\]\n]+)', src))
    columns |= set(re.findall(r'\[([^\[\]=,]+)\]', '\n'.join(re.findall(r'(?ms)^\tpartition .*? = m$.*?(?=^\t\S|\Z)', src))))   # columns used inside Power Query steps
    if path.name == 'expressions.tmdl': columns |= set(re.findall(r'\[([^\[\]=,"{}]+)\]', src)) | set(re.findall(r'#"([^"]+)"', src)) | set(re.findall(r'[\[,]\s*([A-Za-z][\w ]*?) = ', src))   # the same in shared queries
    for line in src.split('\n'):
        ind = len(line) - len(line.lstrip('\t')); s = line.strip()
        if s.startswith('///'): out.append('\t' * ind + '/// ' + tr('description', s[3:].strip(), table)); continue
        if s and mode and ind <= base: mode = None
        if mode is None:
            if re.match(r'(measure|calculationItem)\b', s):
                mode, base = 'dax', ind
                if m := re.match(r"(\s*calculationItem )(?:'([^']+)'|(\S+))( =.*)?$", line):
                    n = tr('data', m[2] or m[3], table + ', calculation item'); line = m[1] + (n if re.fullmatch(r'\w+', n) else "'" + n.replace("'", "''") + "'") + (m[4] or '')
            elif re.match(r'(partition\b.*= m$|expression\b)', s): mode, base = 'm', ind; out.append(line); continue
            elif re.match(r'(partition\b.*= calculated$|column\b.*=)', s): mode, base = 'dax', ind
        if s.startswith('formatString:'):
            f = s[13:].strip(); q = f.startswith('"') and f.endswith('"'); v = f[1:-1].replace('""', '"') if q else f
            if tr.new is None: tr.seen.setdefault(('format', v), []).append(table)
            elif t := tr.new.get(('format', v)): tr.used.add(('format', v)); line = '\t' * ind + 'formatString: ' + t
        elif mode == 'dax' and not re.match(r'(displayFolder|dataCategory|lineageTag|annotation|formatStringDefinition)\b', s):
            line = quoted(line, lambda x: dax_literal(x, tr, table)) if not s.startswith(('//', '--')) else line
        elif mode == 'dax' and s.startswith('displayFolder:'): line = '\t' * ind + 'displayFolder: ' + tr('description', s[14:].strip(), table)
        elif mode == 'm' and 'Binary.FromText' not in line:
            line = quoted(line, lambda x: x if x in columns or re.fullmatch(r'[a-z]{2}-[A-Z]{2}', x) or re.match(r'https?:|data:|[A-Za-z]:\\', x) else tr('data', x, table + ', Power Query'))
        out.append(line)
    return '\n'.join(out)

def lit(o):
    """The text of a {'expr': {'Literal': {'Value': "'text'"}}} node, or None."""
    v = o.get('expr', {}).get('Literal', {}).get('Value') if isinstance(o, dict) and isinstance(o.get('expr'), dict) else None
    return v[1:-1].replace("''", "'") if isinstance(v, str) and len(v) > 1 and v[0] == v[-1] == "'" else None
def report_json(o, tr, where, key=None, in_filter=False):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ('Values', 'Comparison'): in_here = True
            else: in_here = in_filter
            if k in LABELS and (t := lit(v)) is not None: v['expr']['Literal']['Value'] = "'" + tr('label', t, where).replace("'", "''") + "'"
            elif k == 'textRuns':
                for run in v:
                    if isinstance(run.get('value'), str): run['value'] = tr('label', run['value'], where)
            elif k == 'displayName' and isinstance(v, str): o[k] = tr('label', v, where)
            elif in_here and k == 'Literal' and isinstance(v.get('Value'), str) and v['Value'][:1] == "'": v['Value'] = "'" + tr('data', v['Value'][1:-1].replace("''", "'"), where).replace("'", "''") + "'"
            else: report_json(v, tr, where, k, in_here)
        # a field without its own label shows the name of the column: give it a label instead of renaming the column
        if 'queryRef' in o and 'field' in o and 'displayName' not in o:
            n = o.get('nativeQueryRef') or o['queryRef'].split('.')[-1]; t = tr('label', n, where)
            if t != n: o['displayName'] = t
    elif isinstance(o, list):
        for x in o: report_json(x, tr, where, key, in_filter)

def run(root, tr, out=None, culture=None, name=None):
    files = [f for f in sorted(root.rglob('*')) if f.is_file() and '.pbi' not in f.relative_to(root).parts]
    reports = [f for f in files if f.name == 'pages.json']
    if not reports: sys.exit(f'{root}: no PBIP report in the enhanced format (PBIR) here.')
    old = next(root.glob('*.pbip')).stem; new = name or old; pages = {}
    for f in files:
        rel = f.relative_to(root).as_posix()
        if f.name == 'page.json': pages[f.parent.name] = json.loads(f.read_text(encoding='utf-8-sig'))['displayName']
    for f in files:
        rel = f.relative_to(root).as_posix(); raw = f.read_bytes(); text = None
        if f.suffix == '.tmdl':
            src = raw.decode('utf-8-sig').replace('\r\n', '\n'); text = tmdl(f, src, tr) if '/tables/' in rel or f.name == 'expressions.tmdl' else src
            if f.name == 'model.tmdl' and culture: text = re.sub(r'(?m)^\tculture: .*$', f'\tculture: {culture}', text)
        elif f.suffix == '.svg': text = svg_text(raw.decode('utf-8-sig'), tr, f.name)
        elif '/definition/' in rel and f.suffix == '.json':
            j = json.loads(raw.decode('utf-8-sig')); m = re.search(r'/pages/([^/]+)/', rel)
            report_json(j, tr, 'page ' + pages.get(m[1], m[1]) if m and m[1] in pages else f.name); text = json.dumps(j, indent=2, ensure_ascii=False)
        elif name and (f.suffix == '.pbip' or f.name == 'definition.pbir'): text = raw.decode('utf-8-sig').replace(old, new)
        elif name and f.name == '.platform':
            j = json.loads(raw.decode('utf-8-sig')); j['metadata']['displayName'] = new; j['config']['logicalId'] = str(uuid.uuid5(uuid.UUID(j['config']['logicalId']), culture or new)); text = json.dumps(j, indent=2, ensure_ascii=False)
        if out:
            t = out / rel.replace(old, new); t.parent.mkdir(parents=True, exist_ok=True); t.write_bytes(raw if text is None else text.encode('utf8'))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('extract'); a.add_argument('project', type=pathlib.Path); a.add_argument('csv', type=pathlib.Path)
    b = sub.add_parser('apply'); b.add_argument('project', type=pathlib.Path); b.add_argument('csv', type=pathlib.Path); b.add_argument('out', type=pathlib.Path); b.add_argument('--culture'); b.add_argument('--name')
    x = ap.parse_args()
    if x.cmd == 'extract':
        keep = {}
        if x.csv.exists():   # a second run keeps the work already done
            with x.csv.open(encoding='utf-8-sig', newline='') as f: keep = {(r['context'], r['text']): r['translation'] for r in csv.DictReader(f)}
        tr = Texts(); run(x.project, tr)
        with x.csv.open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f); w.writerow(['context', 'text', 'translation', 'where', 'times'])
            for (k, t), wh in sorted(tr.seen.items(), key=lambda i: ('label data description format'.split().index(i[0][0]), i[0][1].lower())): w.writerow([k, t, keep.get((k, t), ''), '; '.join(sorted(set(wh))[:4]), len(wh)])
        print(f'{len(tr.seen)} texts written to {x.csv.name}, {sum(1 for k in tr.seen if keep.get(k))} already translated'); return
    if x.out.exists() and any(x.out.iterdir()): sys.exit(f'{x.out} is not empty. Choose a new folder.')
    with x.csv.open(encoding='utf-8-sig', newline='') as f: new = {(r['context'], r['text']): (r['translation'] if r['context'] == 'data' else r['translation'].strip()) for r in csv.DictReader(f) if r['translation'].strip()}
    tr = Texts(new); run(x.project, tr, x.out, x.culture, x.name)
    left = [k for k in tr.seen if k not in new and k[0] != 'format']; stale = [k for k in new if k not in tr.used]
    long = [(t, new[(k, t)]) for k, t in tr.used if k == 'label' and len(t) < 40 and len(new[(k, t)]) > len(t) * 1.35 + 2]
    twin = [t for k, t in tr.used if k == 'label' and ('data', t) in tr.seen and ('data', t) not in new]
    print(f'{len(tr.used)} texts translated, {len(left)} left as they were, {len(stale)} rows not found in the project')
    for title, rows in (('Not translated', [f'{k}: {t}' for k, t in left]), ('Not found', [f'{k}: {t}' for k, t in stale]), ('Translated as a label but not as data: check that readers do not see both', twin), ('Much longer than the original: look at them in Desktop', [f'{a} -> {b}' for a, b in long])):
        if rows: print(f'\n{title}:'); [print('  ' + r[:150]) for r in rows[:25]]; len(rows) > 25 and print(f'  ... and {len(rows) - 25} more')
if __name__ == '__main__': main()
