"""Opens Power BI files without Power BI: projects (PBIP), templates (.pbit) and the pages of a .pbix, in the new format and in the old one.
The model of a .pbix is packed and is not read here: save the file as a project to have it. Python 3.9+, no extra packages."""
import io, json, pathlib, re, zipfile

low = lambda s: str(s if s is not None else '').lower()
listed = lambda x: x if isinstance(x, list) else []
BOX = re.compile(r'\.(pbix|pbit|zip)$', re.I)

# The visuals of Microsoft in the store that run R. A report may keep only their name, without the code that gives them away
STORE_R = set('PBI_CV_3EEA6E26_A754_4ECA_BE51_C93859851FB2 PBI_CV_7BD71041_0FDE_423E_BAB2_9804ACC742E8_HTML PBI_CV_FC22EF20_6A7C_4F30_B29B_144CD82E5279 PBI_CV_967A08ED_59CD_405F_B41A_8CE2050AD30E PBI_CV_807533A8_7DBB_41E8_AF46_0450D3447E61 PBI_CV_8EDDC07B_EE79_4418_A84C_D73897C0E21F_HTML PBI_CV_8EDDC07B_TBATS outliersDetection7FCA PBI_CV_C20CCA57_54B7_4BB6_A57D_381B530D06EC PBI_CV_9D783E0D_2610_4C22_9576_88AD092AB59E PBI_CV_AD348DC9_41C4_4867_B19O_53F9RDC6IEAS_HTML RHTML_FUNNEL_978302916642 PBI_CV_CAD60C71_FAD5_4B59_A498_A7FB0DDC7A2B'.split())


def decode(b):
    if b[:2] == b'\xff\xfe' or (len(b) > 1 and b[1] == 0): return b.decode('utf-16-le', 'replace').lstrip('\ufeff')
    return b.decode('utf-8', 'replace').lstrip('\ufeff')


def parsed(x):
    """Part of the old format is JSON written inside a text."""
    if not isinstance(x, str): return x
    try: return json.loads(x)
    except ValueError: return None


# ---------- the files of a report: from a folder, or from inside a .pbix, a .pbit or a .zip ----------
def files_of(path, depth=0, blob=None):
    """{path inside: function that reads it}. The files inside a box are written box!/file."""
    out = {}
    if blob is None and path.is_dir():
        for f in sorted(path.rglob('*')):
            parts = f.relative_to(path).parts
            if f.is_file() and not {'.git', '.pbi', 'node_modules'} & set(parts) and not BOX.search(f.name): out['/'.join(parts)] = f.read_bytes
        return out
    box = zipfile.ZipFile(io.BytesIO(blob) if blob is not None else path)
    for n in box.namelist():
        if n.endswith('/'): continue
        at = n.replace('\\', '/')
        if BOX.search(at) and depth < 2:
            for k, v in files_of(None, depth + 1, box.read(n)).items(): out[f'{at}!/{k}'] = v
        else: out[at] = lambda n=n: box.read(n)
    return out


# ---------- the model: TMDL files or one JSON ----------
HEAD = re.compile(r"""^([A-Za-z0-9_]+)(?:[ \t]+('(?:[^']|'')*'|"(?:[^"]|"")*"|[^\s=:]+))?[ \t]*([=:])?[ \t]*(.*)$""")
FLAT = {'annotation', 'extendedProperty', 'changedProperty'}


def bare(s):
    s = str(s if s is not None else '').strip()
    return s[1:-1].replace("''", "'") if s[:1] == "'" else s[1:-1].replace('""', '"') if s[:1] == '"' else s


def pair(s):
    m = re.match(r"^('(?:[^']|'')*'|[^.]+)\.(.+)$", str(s if s is not None else '').strip())
    return (bare(m[1]), bare(m[2])) if m else ('', '')


def deep(s):
    n = spaces = 0
    for c in s:
        if c == '\t': n += 1; spaces = 0
        elif c == ' ':
            spaces += 1
            if spaces == 4: n += 1; spaces = 0
        else: break
    return n


def flush(x):
    lines = x.split('\n'); used = [len(l) - len(l.lstrip()) for l in lines if l.strip()]
    return '\n'.join(l[min(used):] for l in lines).strip() if used else ''


class Node:
    """One object of TMDL: its kind, name, formula, properties and what it has inside."""
    def __init__(self, kind='', name='', depth=-1, doc=''): self.kind, self.name, self.depth, self.doc, self.x, self.kids, self.p = kind, name, depth, doc, None, [], {}
    def all(self, kind): return [k for k in self.kids if k.kind == kind]
    def text(self, kind): return next((k.x for k in self.kids if k.kind == kind), None)


def tmdl(source):
    lines = re.split(r'\r?\n', source); root = Node(); stack = [root]; doc = []; i = 0
    while i < len(lines):
        line = lines[i]; b = line.strip(); i += 1
        if not b: continue
        if b.startswith('///'): doc.append(b[3:].strip()); continue
        depth, m, note = deep(line), HEAD.match(b), ' '.join(doc); doc = []
        if not m: continue
        while stack[-1].depth >= depth: stack.pop()
        up = stack[-1]
        if m[3] == ':' and m[2] is None: up.p[m[1]] = m[4]; continue
        node = Node(m[1], bare(m[2]), depth, note)
        if m[3] == '=':
            x = m[4]
            if x.startswith('```'):
                out = [x[3:]]
                while i < len(lines) and not lines[i].rstrip().endswith('```'): out.append(lines[i]); i += 1
                if i < len(lines): out.append(lines[i].rstrip()[:-3]); i += 1
                x = '\n'.join(out)
            else:
                need = 99 if m[1] == 'calendarColumnGroup' else depth + 1 if m[2] is None or m[1] in FLAT else depth + 2; out = []
                while i < len(lines) and (not lines[i].strip() or deep(lines[i]) >= need): out.append(lines[i]); i += 1
                while out and not out[-1].strip(): out.pop(); i -= 1
                x = x + ('\n' if x and out else '') + (flush('\n'.join(out)) if out else '')
            node.x = flush(x) if x.strip() else ''
        elif m[2] is None: up.p[m[1]] = m[4] or True
        up.kids.append(node); stack.append(node)
    return root


class Table:
    def __init__(self, name): self.name = name; self.auto = bool(re.match(r'(LocalDateTable|DateTableTemplate)_', name)); self.hidden = self.time = self.made = False; self.columns, self.measures, self.items, self.sources = [], [], [], []


class Item:
    """A column or a measure."""
    def __init__(self, table, name, x=None, **more): self.table, self.name, self.x = table, name, x; self.type = self.doc = self.folder = self.format = ''; self.adds = 'default'; self.hidden = False; self.dynamic = None; self.__dict__.update(more)


class Model:
    def __init__(self, name): self.name, self.tables, self.links, self.queries, self.calendars, self.root = name, [], [], [], [], ''
    def index(self):
        """Everything by its name. Power BI does not tell capitals from small letters."""
        self.table = {low(t.name): t for t in self.tables}; self.measure = {low(m.name): m for t in self.tables for m in t.measures}
        self.column = {low(t.name): {low(c.name): c for c in t.columns} for t in self.tables}; self.names = {low(c.name) for t in self.tables if not t.auto for c in t.columns}; return self


def from_tmdl(sources, name):
    M = Model(name)
    def table(o):
        t = Table(o.name); t.hidden = 'isHidden' in o.p; t.time = o.p.get('dataCategory') == 'Time'; M.tables.append(t)
        for c in o.kids:
            if c.kind == 'column': t.columns.append(Item(t, c.name, c.x, type=c.p.get('dataType') or '', hidden='isHidden' in c.p, adds=str(c.p.get('summarizeBy') or 'default')))
            elif c.kind == 'measure': t.measures.append(Item(t, c.name, c.x or '', hidden='isHidden' in c.p, doc=c.doc, folder=c.p.get('displayFolder') or '', format=c.p.get('formatString') or '', dynamic=c.text('formatStringDefinition')))
            elif c.kind == 'calculationGroup':
                for i in c.all('calculationItem'): t.items += [i.x or '', i.text('formatStringDefinition') or '']
            elif c.kind == 'partition': t.sources.append(c.text('source') or ''); t.made = t.made or low(c.x or 'm').startswith('calculated')
            elif c.kind == 'calendar': M.calendars.append(c.name)
    def see(o):
        if o.kind == 'model':
            for k in o.kids: see(k)
        elif o.kind == 'table': table(o)
        elif o.kind == 'relationship': M.links.append({'from': pair(o.p.get('fromColumn')), 'to': pair(o.p.get('toColumn')), 'on': o.p.get('isActive') != 'false', 'two': o.p.get('crossFilteringBehavior') == 'bothDirections', 'many': o.p.get('toCardinality') == 'many'})
        elif o.kind == 'expression': M.queries.append((o.name, o.x or ''))
    for s in sources:
        for o in tmdl(s).kids: see(o)
    return M


def from_json(j, name):
    M = Model(name); m = j.get('model') or j; words = lambda x: '\n'.join(x) if isinstance(x, list) else x; formula = lambda o: words((o or {}).get('expression'))
    for s in m.get('tables') or []:
        t = Table(s.get('name', '')); t.hidden = bool(s.get('isHidden')); t.time = s.get('dataCategory') == 'Time'; M.tables.append(t)
        for c in s.get('columns') or []:
            if c.get('type') != 'rowNumber': t.columns.append(Item(t, c['name'], (formula(c) or '') if c.get('type') == 'calculated' else None, type=c.get('dataType') or '', hidden=bool(c.get('isHidden')), adds=str(c.get('summarizeBy') or 'default')))
        for c in s.get('measures') or []: t.measures.append(Item(t, c['name'], formula(c) or '', hidden=bool(c.get('isHidden')), doc=words(c.get('description')) or '', folder=c.get('displayFolder') or '', format=c.get('formatString') or '', dynamic=formula(c['formatStringDefinition']) or '' if c.get('formatStringDefinition') else None))
        for i in (s.get('calculationGroup') or {}).get('calculationItems') or []: t.items += [formula(i) or '', formula(i.get('formatStringDefinition')) or '']
        for p in s.get('partitions') or []: o = p.get('source') or {}; t.sources.append(formula(o) or words(o.get('query')) or ''); t.made = t.made or low(o.get('type') or 'm').startswith('calculated')
        M.calendars += [c.get('name') for c in s.get('calendars') or []]
    for r in m.get('relationships') or []: M.links.append({'from': (r.get('fromTable', ''), r.get('fromColumn', '')), 'to': (r.get('toTable', ''), r.get('toColumn', '')), 'on': r.get('isActive') is not False, 'two': r.get('crossFilteringBehavior') == 'bothDirections', 'many': r.get('toCardinality') == 'many'})
    M.queries = [(e.get('name', ''), formula(e) or '') for e in m.get('expressions') or []]; return M


# ---------- the old report, one big file, turned into the new one: a file for each page and each visual. So there is only one set of rules ----------
def renamed(o, names):
    if isinstance(o, list): return [renamed(x, names) for x in o]
    if isinstance(o, dict): return {k: {'Entity': names.get(v['Source'], v['Source'])} if k == 'SourceRef' and isinstance(v, dict) and v.get('Source') is not None else renamed(v, names) for k, v in o.items()}
    return o


def roles(w):
    q = w.get('prototypeQuery') or {}; names = {f.get('Name'): f.get('Entity') for f in listed(q.get('From'))}; chosen = {s.get('Name'): s for s in listed(q.get('Select'))}
    return {k: {'projections': [{'field': renamed({a: b for a, b in (chosen.get(p.get('queryRef')) or {}).items() if a not in ('Name', 'NativeReferenceName')}, names), 'queryRef': p.get('queryRef')} for p in listed(L)]} for k, L in (w.get('projections') or {}).items()}


def modern(j):
    F = {}; conf = parsed(j.get('config')) or {}; pods = parsed(j.get('pods')) or []; sections = sorted(listed(j.get('sections')), key=lambda s: s.get('ordinal') or 0)
    F['report.json'] = {'themeCollection': conf.get('themeCollection') or {}, 'objects': conf.get('objects'), 'filterConfig': {'filters': listed(parsed(j.get('filters')))}}; F['pages/pages.json'] = {'pageOrder': [s.get('name') for s in sections]}
    for s in sections:
        c = parsed(s.get('config')) or {}; name = s.get('name'); into = any(p.get('boundSection') == name and p.get('type') == 1 and any(x.get('fieldExpr') for x in listed(parsed(p.get('parameters')))) for p in pods)
        F[f'pages/{name}/page.json'] = {'name': name, 'displayName': s.get('displayName') or name, 'width': s.get('width'), 'height': s.get('height'), 'visibility': 'HiddenInViewMode' if c.get('visibility') == 1 else None, 'type': 'Tooltip' if c.get('type') == 1 else 'Drillthrough' if into else None, 'visualInteractions': c.get('relationships'), 'filterConfig': {'filters': listed(parsed(s.get('filters')))}, 'objects': c.get('objects')}
        for v in listed(s.get('visualContainers')):
            g = parsed(v.get('config')) or {}; w = g.get('singleVisual'); spots = listed(g.get('layouts')); at = next((l.get('position') or {} for l in spots if l.get('id') == 0), {}); id = g.get('name') or str(v.get('id')); base = f'pages/{name}/visuals/{id}/'; group = g.get('singleVisualGroup') or {}
            one = {'name': id, 'position': {'x': v.get('x'), 'y': v.get('y'), 'z': v.get('z'), 'width': v.get('width'), 'height': v.get('height'), 'tabOrder': at['tabOrder'] if at.get('tabOrder') is not None else v.get('tabOrder')}, 'parentGroupName': g.get('parentGroupName'), 'isHidden': ((w.get('display') or {}).get('mode') == 'hidden') if w else group.get('isHidden'), 'filterConfig': {'filters': listed(parsed(v.get('filters')))}}
            one.update({'visual': {'visualType': w.get('visualType'), 'query': {'queryState': roles(w)}, 'objects': w.get('objects'), 'visualContainerObjects': w.get('vcObjects')}} if w else {'visualGroup': group}); F[base + 'visual.json'] = one
            phone = next((l['position'] for l in spots if l.get('id') != 0 and l.get('position')), None)
            if phone: F[base + 'mobile.json'] = {'position': phone}
    def marks(L):
        for b in listed(L):
            if listed(b.get('children')): marks(b['children'])
            elif b.get('name'): F[f"bookmarks/{b['name']}.bookmark.json"] = b
    marks(conf.get('bookmarks'))
    if conf.get('modelExtensions'): F['reportExtensions.json'] = {'entities': [e for x in listed(conf['modelExtensions']) for e in listed(x.get('entities'))]}
    return F


class Report:
    def __init__(self, name, root): self.name, self.root, self.files, self.old, self.model, self.shut = name, root, {}, False, None, False


def open_all(path):
    """The reports of one file or one project, each one with its model if it can be read. Also the models that have no report."""
    path = pathlib.Path(path); files = files_of(path); have = {}; models, reports = [], []; leaf = lambda p: re.sub(r'\.(SemanticModel|Dataset|Report|pbit|pbix|zip)$', '', re.sub(r'!?/$', '', p).split('/')[-1], flags=re.I) or re.sub(r'\.(pbit|pbix|zip|SemanticModel|Dataset|Report)$', '', path.name, flags=re.I)
    def data(p):
        if p not in have: have[p] = decode(files[p]())
        return have[p]
    def group(rx):
        out = {}
        for p in files:
            m = re.match(rx, p)
            if m and not re.search(r'(^|/)(TMDLScripts|\.pbi)/', p): out.setdefault(m[1], []).append(p)
        return out
    for root, L in group(r'(.*?)definition/((?:tables/|roles/|cultures/|perspectives/)?[^/]+\.tmdl)$').items():
        M = from_tmdl([data(p) for p in sorted(L)], leaf(root)); M.root = root
        if M.tables: models.append(M)
    shut = set()
    for root, L in group(r'(.*?)(model\.bim|DataModelSchema|DataModel)$').items():
        read = next((p for p in L if not p.endswith('DataModel')), None); j = parsed(data(read)) if read else None
        if isinstance(j, dict) and ((j.get('model') or {}).get('tables') or j.get('tables')): M = from_json(j, leaf(root)); M.root = root; models.append(M)
        elif not read: shut.add(root)
    seen = set()
    for root in [*group(r'(.*?)definition/pages/.+\.json$'), *group(r'(.*?)(?:Report/Layout|(?<!definition/)report\.json)$')]:
        r = Report(leaf(re.sub(r'(^|!/)Report/$', r'\1', root)), root); base = root + 'definition/'; static = root
        for p in files:
            if p.startswith(base) and p.endswith('.json'):
                j = parsed(data(p))
                if isinstance(j, dict): r.files[p[len(base):]] = j
        if not r.files:
            p = root + 'Report/Layout' if root + 'Report/Layout' in files else root + 'report.json'; j = parsed(data(p))
            if not isinstance(j, dict) or 'sections' not in j: continue
            r.old = True; r.files = modern(j); static = root + 'Report/' if p.endswith('Layout') else root
        if root in seen: continue
        seen.add(root); them = (r.files.get('report.json') or {}).get('themeCollection') or {}
        def theme(n, d):
            p = next((f'{static}StaticResources/{d}/{n}{x}' for x in ('', '.json') if n and f'{static}StaticResources/{d}/{n}{x}' in files), None); j = parsed(data(p)) if p else None; return j if isinstance(j, dict) else {}
        r.custom = (them.get('customTheme') or {}).get('name'); r.theme = theme(r.custom, 'RegisteredResources')
        r.with_r = STORE_R | {p[len(static):].split('/')[1] for p in files if p.startswith(static + 'CustomVisuals/') and p.endswith('.pbiviz.json') and re.search(r'"scriptProviderDefault"|"scriptResult"', data(p))}
        to = ((parsed(data(root + 'definition.pbir')) or {}).get('datasetReference') or {}).get('byPath') if root + 'definition.pbir' in files else None
        if to and to.get('path'):
            s = root.split('/')[:-1]
            for x in to['path'].split('/'):
                if x == '..': s = s[:-1]
                elif x != '.': s.append(x)
            goal = '/'.join(s) + '/'
        else: goal = re.sub(r'Report/$', '', root) if re.search(r'(^|/)(Report/)?$', root) and (root in ('', 'Report/') or '!/' in root) else None
        r.model = next((M for M in models if M.root == goal), None) or (models[0] if goal is None and len(models) == 1 else None); r.shut = r.model is None and goal in shut; reports.append(r)
    used = {id(r.model) for r in reports}; return reports, [M for M in models if id(M) not in used]
