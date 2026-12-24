"""Checks a Power BI project (PBIP) for bugs and weak practices, in the report and in the model. It never changes a file.

  python report_check.py <project folder> [--report check.md] [--json check.json] [--max 5]

Three levels:
  bug       something does not work, or will not work for some readers
  practice  it works, but it is fragile, slow or hard to read
  polish    small things that separate a good report from a careful one
The score is a yardstick of this script, not a Microsoft metric. Python 3.9+, no extra packages.
"""
import argparse, collections, json, os, pathlib, re, sys

DECOR = {'shape', 'basicShape', 'textbox', 'image', 'actionButton', 'pageNavigator', 'bookmarkNavigator'}
SLICERS = {'slicer', 'advancedSlicerVisual', 'listSlicer', 'textSlicer'}
CARDS = {'card', 'cardVisual', 'multiRowCard', 'kpi'}
WEIGHT = {'bug': 8, 'practice': 3, 'polish': 0.5}

class Findings:
    def __init__(self): self.rows = []
    def add(self, level, rule, where, text): self.rows.append({'level': level, 'rule': rule, 'where': where, 'text': text})

def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)
def literal(o):
    """The value of a {'expr': {'Literal': {'Value': ...}}} node, without quotes or type letters."""
    v = o.get('expr', {}).get('Literal', {}).get('Value') if isinstance(o, dict) and isinstance(o.get('expr'), dict) else None
    if not isinstance(v, str): return None
    if v[:1] == "'": return v[1:-1].replace("''", "'")
    return v[:-1] if re.fullmatch(r'-?[\d.]+[DLM]', v) else v
def props(visual, *names):
    """Properties of the formatting cards called names, visual and container together."""
    for part in (visual.get('objects') or {}, visual.get('visualContainerObjects') or {}):
        for n in names:
            for item in part.get(n) or []: yield item.get('properties') or {}

# ---------- colour ----------
def luminance(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)
def contrast(a, b): x, y = sorted((luminance(a), luminance(b)), reverse=True); return (x + .05) / (y + .05)
HEX = re.compile(r'#[0-9A-Fa-f]{6}$')
def colour(o):
    v = literal((o or {}).get('solid', {}).get('color')) if isinstance(o, dict) else None
    return v if v and HEX.match(v) else None

# ---------- model ----------
NAME = r"(?:'((?:[^']|'')+)'|([^\s=:]+))"
def model(root):
    tables, rels, extra = {}, [], {'marked': False, 'auto': []}
    for f in root.glob('*.SemanticModel/definition/tables/*.tmdl'):
        src = f.read_text(encoding='utf-8-sig'); m = re.search(r'^table ' + NAME, src, re.M)
        if not m: continue
        name = (m[1] or m[2]).replace("''", "'"); t = {'columns': {}, 'measures': {}, 'src': src, 'calculated': bool(re.search(r'^\tpartition .*= calculated', src, re.M))}
        if re.search(r'^\tdataCategory: Time', src, re.M): extra['marked'] = True
        if name.startswith(('LocalDateTable_', 'DateTableTemplate_')): extra['auto'].append(name)
        lines = src.split('\n'); i = 0; doc = []
        while i < len(lines):
            line = lines[i]
            if line.startswith('\t///'): doc.append(line.strip(' \t/')); i += 1; continue
            m = re.match(r'\t(column|measure) ' + NAME + r'(?:\s*=\s*(.*))?$', line)
            if not m:
                if line.strip(): doc = []
                i += 1; continue
            body, j = [m[4] or ''], i + 1
            while j < len(lines) and (lines[j].startswith('\t\t') or not lines[j].strip()): body.append(lines[j]); j += 1
            text = '\n'.join(body); meta = dict(re.findall(r'^\t\t(formatString|displayFolder|summarizeBy|dataType|dataCategory|sortByColumn): (.*)$', text, re.M))
            dax = '\n'.join(l for l in body if not re.match(r'\t\t(formatString|displayFolder|summarizeBy|dataType|dataCategory|sortByColumn|lineageTag|sourceColumn|isHidden|isKey|annotation|changedProperty|isNameInferred|isDataTypeInferred|isDefaultLabel|variation|formatStringDefinition|isAvailableInMdx)\b', l)) if m[4] is not None else ''
            t[m[1] + 's'][(m[2] or m[3]).replace("''", "'")] = {**meta, 'hidden': bool(re.search(r'^\t\tisHidden', text, re.M)), 'doc': ' '.join(doc), 'dax': dax}
            doc, i = [], j
        t['levels'] = set(re.findall(r"^\t\tlevel '?([^'\n]+)'?", src, re.M)); tables[name] = t
    for f in root.glob('*.SemanticModel/definition/relationships.tmdl'):
        for b in re.split(r'(?m)^relationship ', f.read_text(encoding='utf-8-sig'))[1:]:
            rels.append({'from': re.search(r'fromColumn: (.*)', b)[1].strip(), 'to': re.search(r'toColumn: (.*)', b)[1].strip(), 'both': 'crossFilteringBehavior: bothDirections' in b, 'many': 'toCardinality: many' in b, 'off': 'isActive: false' in b})
    return tables, rels, extra
def strip(dax): return re.sub(r'(?m)(--|//)(?=(?:[^"\n]*"[^"\n]*")*[^"\n]*$).*$', '', re.sub(r'/\*.*?\*/', '', dax, flags=re.S))
def nude(dax): return re.sub(r'"(?:[^"]|"")*"', '""', strip(dax))
TEXT = r'"[^"]*[A-Za-z]{3}|FORMAT\s*\(|CONCATENATEX|SELECTEDVALUE|USERCULTURE|#[0-9A-Fa-f]{6}'   # the measure returns words, not a number
RESERVED = set('action add after all alter and append as asc average avg axis before begin blank boolean by cache calculate calculation calculations call caption case cell cells chapters children close column columns contains count create crossjoin cube current date define delete dense desc descendants description dimension dimensions distinct double drop else empty end error evaluate except false filter for freeze from generate global goal group hidden hierarchy id if in insert intersect into is item join key kpi language level levels log max measure median member members min model name natural not null on open or order ordered pages parent path percent properties property rank refresh return rollup row rows scope sections select self session set shape siblings skip start static status sum switch table text then this top topn totals trend true type under union update url use username using value values var variance version visible visual weight when where with xor'.split())   # tested one by one in Power BI Desktop 2.151
REF = re.compile(r"(?:'((?:[^']|'')+)'|\b([A-Za-z_À-ÿ][\wÀ-ÿ]*))?\[([^\[\]]+)\]")

def check_model(tables, rels, extra, F):
    known = {t: set(v['columns']) | set(v['measures']) for t, v in tables.items()}; measures = {m: t for t, v in tables.items() for m in v['measures']}
    low = {t.lower(): {c.lower() for c in cs} for t, cs in known.items()}; low_m = {m.lower() for m in measures}
    strings = {c.lower() for v in tables.values() for c, x in v['columns'].items() if x.get('dataType') == 'string'}
    texts = {n.lower() for v in tables.values() for n, m in v['measures'].items() if not m.get('formatString') and re.search(TEXT, m['dax'])}
    for t, v in tables.items():
        for n, m in v['measures'].items():
            raw, dax, where = m['dax'], nude(m['dax']), f'{t}[{n}]'
            own = {x.lower() for x in re.findall(r'"@?([^"]+)"\s*,', strip(raw))} | {'value'}
            for a, b, c in REF.findall(dax):
                tab = (a or b).replace("''", "'")
                if tab and tab.lower() in low:
                    if c.lower() not in low[tab.lower()]: F.add('bug', 'missing-field', where, f'uses {tab}[{c}], which is not in the model')
                elif not tab and c.lower() not in low_m and c.lower().lstrip('@') not in own and not c.startswith('@') and c.lower() not in low[t.lower()]: F.add('bug', 'missing-field', where, f'uses [{c}], which is not in the model')
            svg = '<svg' in raw
            for x in {x for x in re.findall(r'\bVAR\s+(\w+)', dax, re.I) if x.lower() in RESERVED}: F.add('bug', 'reserved-name', where, f'uses {x} as the name of a variable. DAX reserves that word and the measure fails')
            if re.search(r'(?<![<*/])/(?![*/>])\s*(?!\s*\d)[\[\(A-Za-z]', dax): F.add('practice', 'divide', where, 'divides with "/". DIVIDE does not fail when the second number is zero')
            if re.search(r'\bIFERROR\s*\(', dax, re.I): F.add('practice', 'iferror', where, 'IFERROR hides real errors and is slow. Test for the exact case')
            if re.search(r'CALCULATE(?:TABLE)?\s*\((?:[^()]|\([^()]*\))*,\s*FILTER\s*\(\s*(?!ALL|VALUES|KEEPFILTERS|DISTINCT)\'?[\w ]+\'?\s*,', dax, re.I): F.add('practice', 'filter-table', where, 'filters a whole table inside CALCULATE. Filter the column instead')
            if svg: check_svg(raw, where, F)
            else:
                words = any(c.lower() in strings or c.lower() in texts for _, _, c in REF.findall(dax)) and not re.search(r'\b(SUMX?|COUNT\w*|AVERAGEX?|DIVIDE|DISTINCTCOUNT)\s*\(', dax)
                if not words and not m.get('formatString') and 'formatStringDefinition' not in raw and not re.search(TEXT, raw): F.add('polish', 'format', where, 'has no number format')
            if not m['doc'] and not m['hidden']: F.add('polish', 'description', where, 'has no description. People and AI tools read it')
        for n, c in v['columns'].items():
            keyish = re.search(r'(\bid|\bkey|_id|_key|code)$', n, re.I)
            if c.get('summarizeBy', 'none') != 'none' and (keyish or re.search(r'\b(year|month|quarter|week|day|año|mes)\b', n, re.I)): F.add('practice', 'auto-sum', f'{t}[{n}]', f'adds itself up ({c["summarizeBy"]}). Set it to none')
            if c.get('dataType') == 'double' and keyish: F.add('practice', 'decimal-key', f'{t}[{n}]', 'is a key stored as a decimal. Use a whole number')
    for r in rels:
        if r['both']: F.add('practice', 'two-way', f"{r['from']} - {r['to']}", 'filters in both directions. It can give two answers to one question')
        if r['many']: F.add('practice', 'many-to-many', f"{r['from']} - {r['to']}", 'joins many to many. Add a table with one row per value')
    if extra['auto']: F.add('practice', 'auto-date', 'model', f"{len(extra['auto'])} automatic date tables. Turn off Auto date/time and use one calendar")
    dates = [t for t, v in tables.items() if any(c.get('dataType') == 'dateTime' for c in v['columns'].values())]
    clever = any(re.search(r'\b(SAMEPERIODLASTYEAR|DATEADD|TOTALYTD|DATESYTD|PARALLELPERIOD|DATESINPERIOD)\s*\(', nude(m['dax']), re.I) for v in tables.values() for m in v['measures'].values())
    if dates and clever and not extra['marked']: F.add('practice', 'date-table', 'model', 'uses time intelligence without a marked date table')

NUMBER = re.compile(r"(?:=|\s|,|[MLHVCQSTAZ(])$")
def check_svg(raw, where, F):
    """Images written in DAX. A number with decimals takes a comma in Spanish, German or French, and the drawing breaks."""
    s = strip(raw); one = s.replace('\n', ' ')
    if 'xmlns' not in s: F.add('bug', 'svg-xmlns', where, 'the image has no xmlns and stays blank')
    if re.search(r"""(?:fill|stroke|stop-color|href)='#""", s): F.add('bug', 'svg-hash', where, 'uses # inside the image. Write %23')
    decimals = {n for n, e in re.findall(r'(?m)^\s*VAR (\w+) =\s*(.*)$', s) if loose(e)} | {n for n, e in re.findall(r'"(@\w+)", (.*?),?$', s, re.M) if loose(e)}
    for left, e in re.findall(r"([^\"]{0,14})\"\s*&\s*((?:[^\"&]|\"[^\"<>='/ ]*\")+?)\s*&\s*\"", one):
        if not re.search(r"(=\'|[ ,(MLHVCQ])$", left): continue
        if loose(e) or any(re.search(rf'(?<![\w@]){d}\b', e) for d in decimals if not re.search(r'ROUND|INT|FORMAT|SUBSTITUTE', e)): F.add('bug', 'svg-decimal', where, f'joins a number with decimals ({e.strip()[:46]}). In Spanish it is written with a comma and breaks the image. Use ROUND(x, 0)'); break
    if not re.search(r'dataCategory: ImageUrl', raw): pass
def loose(e):
    """True when an expression clearly produces decimals and nothing rounds it."""
    e = e.strip()
    if re.match(r'(FORMAT|SUBSTITUTE|INT|IF|SWITCH|CONCATENATEX|"|MAXX|MINX|SELECTEDVALUE)\b|^"', e): return False
    if m := re.match(r'(?:ROUND|ROUNDUP|ROUNDDOWN)\s*\(.*,\s*(-?\d+)\s*\)$', e): return int(m[1]) > 0
    if re.match(r'(ROUND|MAX|MIN)', e): return bool(re.search(r',\s*[1-9]\s*\)$', e)) and e.startswith('ROUND')
    return bool(re.search(r'\*\s*\d*\.\d+|\bDIVIDE\s*\(|/\s*\d', re.sub(r'(ROUND|INT)\s*\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)', '1', e)))

# ---------- report ----------
def check_report(root, tables, F):
    for rep in root.glob('*.Report'):
        base = rep / 'definition'
        if not (base / 'pages').exists(): F.add('practice', 'old-format', rep.name, 'is not in the PBIR format, so its pages cannot be checked'); continue
        own = {}
        if (base / 'reportExtensions.json').exists():
            for e in load(base / 'reportExtensions.json').get('entities', []): own.setdefault(e['name'], set()).update(m['name'] for m in e.get('measures', []))
        report = load(base / 'report.json'); ids = {}; fonts, colours = collections.Counter(), collections.Counter()
        if not (report.get('themeCollection') or {}).get('customTheme'): F.add('practice', 'theme', rep.name, 'has no theme of its own. One theme file changes every colour at once')
        pages = [p for p in sorted((base / 'pages').iterdir()) if (p / 'page.json').exists()]
        for p in pages: ids[p.name] = load(p / 'page.json')
        marks = {b.stem.replace('.bookmark', '') for b in (base / 'bookmarks').glob('*.bookmark.json')} if (base / 'bookmarks').exists() else set()
        backs = theme_backs(rep, report)
        for p in pages: check_page(p, ids, marks, tables, own, F, fonts, colours, backs)
        if len(fonts) > 3: F.add('polish', 'fonts', rep.name, f'uses {len(fonts)} fonts: {", ".join(list(fonts)[:5])}')
        if len(colours) > 24: F.add('polish', 'colours', rep.name, f'has {len(colours)} colours typed by hand. Put them in the theme')

def theme_backs(rep, report):
    """The solid background that the theme gives to each kind of visual. '*' is the one for all."""
    name = ((report.get('themeCollection') or {}).get('customTheme') or {}).get('name'); f = rep / 'StaticResources' / 'RegisteredResources' / str(name)
    if not name or not f.is_file(): return {}
    try: styles = load(f).get('visualStyles') or {}
    except ValueError: return {}
    out = {}
    for kind, s in styles.items():
        for q in ((s.get('*') or {}).get('background') or []) if isinstance(s, dict) else []:
            c = ((q.get('color') or {}).get('solid') or {}).get('color')
            if isinstance(c, str) and HEX.match(c): out[kind] = c if q.get('show', True) and not q.get('transparency') else None
    return out

def check_page(p, ids, marks, tables, own, F, fonts, colours, backs={}):
    page = ids[p.name]; title = page.get('displayName', p.name); W, H = page.get('width', 1280), page.get('height', 720)
    special = (page.get('pageBinding') or {}).get('type') in ('Tooltip', 'Drillthrough') or page.get('type') in ('Tooltip', 'Drillthrough')
    vis = {}
    for f in (p / 'visuals').glob('*/visual.json') if (p / 'visuals').exists() else []: v = load(f); vis[v.get('name', f.parent.name)] = v
    if re.fullmatch(r'(Page|Página) \d+', title): F.add('polish', 'page-name', title, 'still has the default name')
    for i in page.get('visualInteractions') or []:
        for k in ('source', 'target'):
            if i.get(k) not in vis: F.add('bug', 'dead-interaction', title, f'an interaction names a visual that is not on the page ({i.get(k)}). The page may stop loading data'); break
    data, boxes, clear = [], [], set(); seen = not special and page.get('visibility') != 'HiddenInViewMode'   # design rules only for the pages people open
    for n, v in vis.items():
        kind = (v.get('visual') or {}).get('visualType', 'group'); pos = v['position']; where = f'{title} / {n}'; hidden = v.get('isHidden'); inside = v.get('parentGroupName')
        box = (pos['x'], pos['y'], pos['x'] + pos['width'], pos['y'] + pos['height'])
        if inside in vis: q = vis[inside]['position']; box = (box[0] + q['x'], box[1] + q['y'], box[2] + q['x'], box[3] + q['y']); hidden = hidden or vis[inside].get('isHidden')
        spare = 30 if kind in DECOR else 1   # a picture may carry its shadow
        if box[0] < -spare or box[1] < -spare or box[2] > W + spare or box[3] > H + spare: F.add('bug' if kind not in DECOR else 'polish', 'off-page', where, f'goes past the edge of the page ({W:.0f} x {H:.0f})')
        if kind == 'group': continue
        view = v['visual']
        for node in walk(v):
            for part in ('Column', 'Measure'):
                x = node.get(part)
                if isinstance(x, dict) and isinstance(x.get('Expression'), dict):
                    e, prop = (x['Expression'].get('SourceRef') or {}).get('Entity'), x.get('Property')
                    if e is None or not tables: continue
                    if e not in tables and e not in own: F.add('bug', 'missing-field', where, f'uses the table {e}, which is not in the model')
                    elif prop not in (tables.get(e, {}).get('columns', {}) if part == 'Column' else {**tables.get(e, {}).get('measures', {}), **{m: 1 for m in own.get(e, ())}}): F.add('bug', 'missing-field', where, f'uses {e}[{prop}], which is not in the model')
        for pr in props(view, 'visualLink'):
            to, mark = literal(pr.get('navigationSection')), literal(pr.get('bookmark')); kind_ = literal(pr.get('type'))
            if to and to not in ids: F.add('bug', 'dead-link', where, f'goes to a page that does not exist ({to})')
            if mark and mark not in marks: F.add('bug', 'dead-link', where, f'opens a bookmark that does not exist ({mark})')
            if kind_ == 'PageNavigation' and not to: F.add('bug', 'dead-link', where, 'is a page button without a page')
        for pr in props(view, 'visualTooltip'):
            to = literal(pr.get('section'))
            if to and to not in ids: F.add('bug', 'dead-tooltip', where, f'shows a tooltip page that does not exist ({to})')
        for node in walk(view):
            if (s := literal(node.get('fontFamily'))): fonts[s.split(',')[0].strip("' ")] += 1
            size = literal(node.get('fontSize')) or literal(node.get('textSize'))
            if size and re.fullmatch(r'[\d.]+', size) and 2 < float(size) < 9: F.add('practice', 'small-text', where, f'has text of {size} points. Use 9 or more'); break
        for node in walk(view):
            if (c := colour(node)): colours[c.upper()] += 1
        back = next((colour(q.get('color')) for q in props(view, 'background') if literal(q.get('show')) != 'false' and colour(q.get('color')) and (literal(q.get('transparency')) or '0') in ('0', '0.0')), None)
        if not back and kind not in DECOR and not any(props(view, 'background')): back = backs.get(kind, backs.get('*'))   # the theme decides
        if back:
            for q in props(view, 'title', 'subTitle'):
                if literal(q.get('show')) != 'false' and (c := colour(q.get('fontColor'))) and contrast(c, back) < 4.5: F.add('practice', 'contrast', where, f'its title has a contrast of {contrast(c, back):.1f}. Reach 4.5')
        if kind in DECOR or special: continue
        alt = next((q['altText'] for q in props(view, 'general') if q.get('altText')), None)
        if not alt and kind not in SLICERS and not hidden: F.add('polish', 'alt-text', where, f'({kind}) has no alternative text for screen readers')
        shown = any(literal(q.get('show')) == 'true' and (q.get('text') or q.get('titleText')) for q in props(view, 'title'))
        if seen and kind in ('pieChart', 'donutChart'): F.add('practice', 'pie', where, 'is a pie. From four parts on, sorted bars are easier to compare')
        if seen and kind == 'gauge': F.add('practice', 'gauge', where, 'uses a lot of space for one number. A card with the gap to the target says the same')
        if seen:
            typed = list(dict.fromkeys(c for q in props(view, 'dataPoint') if (c := colour(q.get('fill'))))); tones = [luminance(c) for c in typed]
            if len(typed) > 4 and not any(all(b - a < .03 for a, b in zip(q, q[1:])) for q in (tones, tones[::-1])):   # a scale from light to dark is fine
                F.add('practice', 'rainbow', where, f'has {len(typed)} colours chosen by hand. Keep one for what matters and leave the rest quiet')
            text = next((literal(q.get('text')) for q in props(view, 'title') if literal(q.get('show')) != 'false' and literal(q.get('text'))), '') or ''
            if re.match(r'(sum|count|average|suma|recuento|promedio) (of|de) ', text, re.I) or text.count(',') > 1: F.add('practice', 'raw-title', where, f'has an automatic title ("{text[:50]}"). Say what the reader should look for')
            fields = len((view.get('query', {}).get('queryState') or {}).get('Values', {}).get('projections', []))
            if kind == 'tableEx' and fields > 8: F.add('practice', 'wide-table', where, f'has {fields} columns. Nobody reads them all: leave the ones that lead to a decision')
        if not hidden and not inside: data.append(n); boxes.append((n, kind, box, pos.get('z', 0))); clear.update([n] if any(literal(q.get('show')) == 'false' for q in props(view, 'background')) else [])
    for i, (a, ka, x, _) in enumerate(boxes):
        for b, kb, y, _ in boxes[i + 1:]:
            w, h = min(x[2], y[2]) - max(x[0], y[0]), min(x[3], y[3]) - max(x[1], y[1])
            if w > 6 and h > 6:
                small = min((x[2] - x[0]) * (x[3] - x[1]), (y[2] - y[0]) * (y[3] - y[1])); share = w * h / small
                if .04 < share < .9: F.add('practice', 'overlap', title, f'{a} and {b} cover each other ({share:.0%} of the small one)')
    if seen:
        large = [x for n, _, x, _ in boxes if n not in clear and (x[2] - x[0]) * (x[3] - x[1]) > W * H * .02 and x[3] - x[1] > 60]
        off = sum(any(2 < abs(x[k] - y[k]) < 13 for y in large) for x in large for k in (0, 1))
        if off > 3: F.add('practice', 'alignment', title, f'has {off} edges that almost line up. Put them on the same line: the eye notices a difference of 5 pixels')
        room = sum((x[2] - x[0]) * (x[3] - x[1]) for _, k, x, _ in boxes if k == 'slicer') / (W * H)
        if room > .08: F.add('practice', 'filter-space', title, f'gives {room:.0%} of the page to filters. Put them in a panel that opens')
    if not special and len(data) > 24: F.add('polish', 'crowded', title, f'asks for data {len(data)} times. Fewer visuals load faster and read better')

def report(rows, name, most):
    count = collections.Counter(r['level'] for r in rows); rules = collections.defaultdict(list)
    for r in rows: rules[(r['level'], r['rule'])].append(r)
    lost = sum(WEIGHT[l] * min(len(v), 4) for (l, _), v in rules.items()); score = max(0, round(100 - lost))
    out = [f'# {name}', '', f'Score: {score} of 100. Bugs: {count["bug"]}. Practices: {count["practice"]}. Polish: {count["polish"]}.', '']
    for level in WEIGHT:
        group = {k: v for k, v in rules.items() if k[0] == level}
        if group: out += [f'## {level.capitalize()}', '']
        for (_, rule), v in sorted(group.items(), key=lambda x: -len(x[1])):
            out += [f'**{rule}** ({len(v)})'] + [f'- {r["where"]}: {r["text"]}' for r in v[:most]] + ([f'- and {len(v) - most} more'] if len(v) > most else []) + ['']
    return score, '\n'.join(out)

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('project', type=pathlib.Path); a.add_argument('--report', type=pathlib.Path); a.add_argument('--json', type=pathlib.Path); a.add_argument('--max', type=int, default=5); x = a.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    if not list(x.project.glob('*.Report')): sys.exit('No <name>.Report folder here. Save the file as a Power BI project first: File > Save as > .pbip')
    if os.name == 'nt' and (long := max((len(os.path.join(d, n)) for d, _, names in os.walk(x.project.resolve()) for n in names), default=0)) > 259:
        sys.exit(f'The folder is too deep for Windows: one path has {long} characters and the limit is 259. Copy the project to a short folder, such as C:\\reports, and try again')
    F = Findings(); tables, rels, extra = model(x.project)
    if tables: check_model(tables, rels, extra, F)
    check_report(x.project, tables, F); score, text = report(F.rows, x.project.resolve().name, x.max); print(text)
    if x.report: x.report.write_text(text, encoding='utf-8')
    if x.json: x.json.write_text(json.dumps({'score': score, 'findings': F.rows}, ensure_ascii=False, indent=1), encoding='utf-8')
if __name__ == '__main__': main()
