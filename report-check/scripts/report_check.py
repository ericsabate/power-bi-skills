"""Checks Power BI reports, their pages and their model, and says what stops working in 2027, what is broken and what can be better. It never changes a file.

  python report_check.py <report> [more reports or folders] [--lang en|es] [--report check.md] [--json check.json] [--csv table.csv] [--max 6] [--fail-on soon|bug|practice|polish|<score>]

A report is the folder of a project (PBIP), a .pbix, a .pbit or a .zip. With a folder of reports you get a table, one row for each.
Four levels:
  soon      Microsoft takes it away during 2027
  bug       something does not work, or will not work for some readers
  practice  it works, but it is fragile, slow or hard to read
  polish    small things that separate a good report from a careful one
The words of each rule are in rules.json. The same rules run in the browser: https://ericsabate.com/power-bi-report-checker.html
The score is a yardstick of these rules, not a Microsoft metric. Python 3.9+, no extra packages.
"""
import argparse, csv, json, math, pathlib, re, sys
from dax import Reader, column, lex, low, quoted
from pbi_files import BOX, listed, open_all

RULES = json.loads((pathlib.Path(__file__).parent / 'rules.json').read_text(encoding='utf-8'))
LEVELS = ('soon', 'bug', 'practice', 'polish'); COST = {'soon': .12, 'bug': .12, 'practice': .05, 'polish': .015}
OF_MODEL = set('missing-field units-twice format-comma reserved-name svg-xmlns svg-hash svg-decimal secret divide iferror filter-table plus-zero debug-left auto-sum decimal-key two-way many-to-many auto-date date-table one-table local-path description format number-as-text visible-key asleep measure-with-table column-without-table folders'.split())
# the words that DAX does not accept as the name of a variable, tested one by one in Power BI Desktop
RESERVED = set('action add after all alter and append as asc average avg axis before begin blank boolean by cache calculate calculation calculations call caption case cell cells chapters children close column columns contains count create crossjoin cube current date define delete dense desc descendants description dimension dimensions distinct double drop else empty end error evaluate except false filter for freeze from generate global goal group hidden hierarchy id if in insert intersect into is item join key kpi language level levels log max measure median member members min model name natural not null on open or order ordered pages parent path percent properties property rank refresh return rollup row rows scope sections select self session set shape siblings skip start static status sum switch table text then this top topn totals trend true type under union update url use username using value values var variance version visible visual weight when where with xor'.split())
DECOR = {'shape', 'basicShape', 'textbox', 'image', 'actionButton', 'pageNavigator', 'bookmarkNavigator'}; SLICERS = {'slicer', 'advancedSlicerVisual', 'listSlicer', 'textSlicer'}; CARDS = {'card', 'cardVisual', 'multiRowCard', 'kpi'}
CHARTS = re.compile(r'^(clustered|stacked|hundredPercentStacked)?(bar|column|area|line)Chart$|^(line\w+ComboChart|pieChart|donutChart|scatterChart|treemap|funnel|waterfallChart|ribbonChart|filledMap|map|azureMap|shapeMap)$', re.I); AXES = re.compile(r'^(clustered|stacked)?(bar|column|area|line)Chart$|^line\w+ComboChart$|^scatterChart$', re.I); BARS = re.compile(r'(bar|column|area)Chart$|ComboChart$|^waterfallChart$', re.I)
FRESH = re.compile(r'refresh|updated|up to date|\bdata (as of|until|through|up to)\b|\bas of\b|last (load|update|day of data)|actualiza|refresco|últim[oa] (carga|dato|día con datos)|\bdatos (a|al|hasta)\b', re.I)
CLEVER = set('sameperiodlastyear dateadd totalytd totalqtd totalmtd datesytd datesqtd datesmtd parallelperiod datesinperiod previousmonth previousyear'.split())
TEXT = re.compile(r'"[^"]*[A-Za-z]{3}|FORMAT\s*\(|CONCATENATEX|SELECTEDVALUE|USERCULTURE|#[0-9A-Fa-f]{6}', re.I)
SECRET = (re.compile(r'\b(password|passwd|pwd|secret|api[_ -]?key|apikey|access[_ -]?token|client[_ -]?secret)"?\s*=\s*"[^"]{6,}"', re.I), re.compile(r'[?&](key|api_?key|token|sig|code|access_token)=[A-Za-z0-9%._~+/-]{12,}', re.I), re.compile(r'"Bearer [A-Za-z0-9._~+/-]{12,}'))
PERIOD = re.compile(r'(^|[\s_])(year|month|quarter|week|day|año|mes|trimestre|semana|d[ií]a)([\s_]|$)', re.I); HEX = re.compile(r'#[0-9A-Fa-f]{6}$')


def is_code(n):
    """Product key, ProductKey, product_id, Clave de producto."""
    return bool(re.search(r'(^|[\s_-])(id|key|code|clave|c[oó]digo|cod)$|^(id|key|clave|c[oó]digo|cod)[\s_-]', n, re.I) or re.search(r'[a-z](ID|Id|Key|Code)$', n))


def whole(x): return int(x) if float(x).is_integer() else x
def rounded(x): return math.floor(x + .5)


# ---------- the model ----------
def check_model(M, add, shown):
    M.index(); T = [t for t in M.tables if not t.auto]; autos = len(M.tables) - len(T); measures = [m for t in T for m in t.measures]
    writers = {low(n) for m in measures for n in re.findall(r'\[([^\[\]]+)\]', m.dynamic or '')}; memo, awake, clever = {}, set(), False
    for t in T:
        for m in t.measures:
            where = f'{t.name}[{m.name}]'; X = lex(m.x); L = [low(x) for x in X]; said = {low(x[1:-1]) for x in X if x[0] == '"'}; at = lambda k: X[k] if 0 <= k < len(X) else ''; is_word = lambda s: bool(re.match(r'[^\W\d]', s)); calls = []
            def say(rule, **args): add(rule, where, args)
            if 'calendar' in L or 'calendarauto' in L: said.add('date')
            if 'generateseries' in L or '{' in L: said |= {'value' + str(k) for k in ('', *range(1, 10))}
            def number(s):
                try: return float(s) > 0
                except ValueError: return False
            fixed = {L[i + 1] for i, w in enumerate(L) if w == 'var' and at(i + 2) == '=' and number(at(i + 3)) and low(at(i + 4)) in ('var', 'return')}      # a name for a plain number is never zero
            for i, x in enumerate(X):
                w, after, before = L[i], at(i + 1), at(i - 1)
                if x == '(': calls.append(L[i - 1] if is_word(before) else ''); continue
                if x == ')': calls = calls[:-1]; continue
                if x[0] == '[':
                    table = quoted(before) if before[:1] == "'" else before if is_word(before) and low(before) in M.table else None; n = column(x); k = low(n)
                    if before == '.': continue
                    if table:
                        if low(table) not in M.table: say('missing-field', f=f'{table}[{n}]'); continue
                        if k in M.column[low(table)]: continue
                        say('measure-with-table' if k in M.measure and M.measure[k].table is M.table[low(table)] else 'missing-field', f=f'{table}[{n}]')
                    elif k not in M.measure and n[:1] != '@' and k not in said and '@' + k not in said:
                        if k in M.column[low(t.name)]: say('column-without-table', f=f'[{n}]')
                        elif k not in M.names: say('missing-field', f=f'[{n}]')
                    continue
                if w == 'var' and low(after) in RESERVED and at(i + 2) == '=': say('reserved-name', x=after)
                if x == '/' and re.match(r"[\[(_']|[^\W\d]", after) and low(after) not in fixed and low(after) not in ('power', 'exp', 'pi', 'sqrt'): say('divide')
                if w == 'iferror' and after == '(': say('iferror')
                if w == 'evaluateandlog' and after == '(': say('debug-left')
                if w == 'filter' and after == '(' and calls and calls[-1] in ('calculate', 'calculatetable'):
                    a = at(i + 2)
                    if at(i + 3) == ',' and low(quoted(a) if a[:1] == "'" else a) in M.table: say('filter-table')
                if w == 'userelationship':
                    def pick(k): a, b = at(k), at(k + 1); return low(quoted(a) if a[:1] == "'" else a) + '|' + low(column(b)) if a and b[:1] == '[' else ''
                    j = X.index(',', i + 2) if ',' in X[i + 2:] else -1; a, b = pick(i + 2), pick(j + 1) if j > 0 else ''; awake |= {a + '>' + b, b + '>' + a}
                if w in CLEVER and after == '(': clever = True
            last = len(L) - 1 - L[::-1].index('return') + 1 if 'return' in L else 0; tail = X[last:]
            if len(tail) > 2 and (tail[-2:] == ['+', '0'] or tail[:2] == ['0', '+']) and (shown is None or low(m.name) in shown): say('plus-zero')
            if low(at(last)) == 'format' and at(last + 1) == '(' and X[-1] == ')':
                d, end = 0, -1
                for i in range(last + 1, len(X)):
                    d += (X[i] == '(') - (X[i] == ')')
                    if X[i] == ')' and d == 0: end = i; break
                if end == len(X) - 1 and re.fullmatch(r'"[#0.,%€$£ ;()+-]+"', X[-2]): say('number-as-text')
            r = Reader(m.x, M, t.name, memo); kind = r.run()
            if '<svg' in m.x:      # pictures written in DAX. A number with decimals takes a comma in Spanish, German or French, and the drawing breaks
                s = re.sub(r'(?m)(--|//)(?=(?:[^"\n]*"[^"\n]*")*[^"\n]*$).*$', '', re.sub(r'/\*[\s\S]*?\*/', '', m.x))
                if 'xmlns' not in s: say('svg-xmlns')
                if re.search(r"(?:fill|stroke|stop-color|href)='#", s): say('svg-hash')
                if r.inside_tag: say('svg-decimal', x=r.inside_tag[0])
            elif kind != 'text' and not m.hidden and not (m.format or m.dynamic) and low(m.name) not in writers and (kind or not TEXT.search(m.x)): say('format')
            f = lost(m, X)
            if f: say('format-comma', x=f)
            if not m.doc and not m.hidden: say('description')
    ends = {low(r['from'][0]) + '|' + low(r['from'][1]) for r in M.links}
    for t in T:
        for c in t.columns:
            where, code, seen = f'{t.name}[{c.name}]', is_code(c.name), not c.hidden and not t.hidden
            if c.adds in ('sum', 'average') and seen and (code or PERIOD.search(c.name)): add('auto-sum', where, {'x': c.adds})
            if c.type == 'double' and code: add('decimal-key', where)
            if seen and code and low(t.name) + '|' + low(c.name) in ends: add('visible-key', where)
        if len(t.measures) > 30 and not any(m.folder for m in t.measures): add('folders', t.name, {'n': len(t.measures)})
    auto = lambda n: low(n) in M.table and M.table[low(n)].auto; real = [r for r in M.links if not auto(r['from'][0]) and not auto(r['to'][0])]
    for r in real:
        (a, b), (c, d) = r['from'], r['to']; where = f'{a}[{b}] - {c}[{d}]'
        if r['two']: add('two-way', where)
        if r['many']: add('many-to-many', where)
        if not r['on'] and f'{low(a)}|{low(b)}>{low(c)}|{low(d)}' not in awake and not any(re.search('USERELATIONSHIP', x, re.I) for t in T for x in t.items): add('asleep', where)
    if autos: add('auto-date', 'model', {'n': autos})
    if clever and not autos and any(c.type == 'dateTime' for t in T for c in t.columns) and not any(t.time for t in T) and not M.calendars: add('date-table', 'model')
    solid = [t for t in T if not t.made and t.columns]
    if len(solid) == 1 and len(solid[0].columns) > 15 and not real: add('one-table', solid[0].name, {'n': len(solid[0].columns)})
    for n, x in M.queries + [(t.name, x) for t in T if not t.made for x in t.sources]:
        s = re.sub(r'(?m)^\s*//.*$', '', re.sub(r'/\*[\s\S]*?\*/', '', str(x or '')))
        if any(p.search(s) for p in SECRET): add('secret', n)
        if re.search(r'"[A-Za-z]:\\', s): add('local-path', n)


# ---------- small tools for the pages ----------
def walk(o, skip=None):
    if isinstance(o, dict):
        yield o
        for k, v in o.items():
            if k != skip: yield from walk(v, skip)
    elif isinstance(o, list):
        for v in o: yield from walk(v, skip)


def inner(o, *path):
    for k in path: o = o.get(k) if isinstance(o, dict) else None
    return o


def literal(o):
    """The value of {'expr': {'Literal': {'Value': ...}}}, without quotes or type letters."""
    v = inner(o, 'expr', 'Literal', 'Value')
    if not isinstance(v, str): return None
    return v[1:-1].replace("''", "'") if v[:1] == "'" else v[:-1] if re.fullmatch(r'-?[\d.]+[DLM]', v) else v


def by_hand(view, bars):
    """The limits of an axis that somebody wrote: what falls outside is not drawn. From 0 to 1 or to 100 is a whole percentage, and an axis nobody sees is part of a drawing."""
    for t in props(view, 'categoryAxis', 'valueAxis'):
        if off(t): continue
        a, b = (m and (m[1] or m[2]) for m in (re.fullmatch(r"(-?[\d.]+)|datetime'(\d{4}-\d\d-\d\d).*'", literal(t.get(k)) or '') for k in ('start', 'end'))); day = lambda x: '-' in x[1:]
        if a and not bars and not day(a) and float(a) > 1 or b and (day(b) or float(b) not in (1, 100)): return f'{a or ""} … {b or ""}'.strip()


def props(view, *names):
    """The properties of the formatting cards with these names, the ones of the visual and the ones of its box."""
    return [i.get('properties') or {} for part in (view.get('objects') or {}, view.get('visualContainerObjects') or {}) for n in names for i in listed(part.get(n))]


def off(q): return literal(q.get('show')) == 'false'


# A format such as #,0,,.0"M" already divides. If the visual keeps its units on automatic it divides again, and a card says 0.0MM.
# Tried in Power BI Desktop with every kind of visual here
def divides(f): return bool(re.search(r'[0#],+(?![0#,])', re.sub(r'"[^"]*"|\\.', '', f or '').split(';')[0]))
def in_short(m): return divides(m.format) or any(divides(x.replace('""', '"')) for x in re.findall(r'"((?:[^"]|"")*)"', m.dynamic or ''))
AGAIN = {'0', '1000', '1000000', '1000000000', '1000000000000'}


# In the format of a measure the comma divides just before the decimal point or at the end, and nowhere else: #,0,"K" writes 12,345,678K.
# FORMAT, in DAX, also accepts it after the last whole digit. After the decimals it fails in both
def idle(f, dax=False):
    s = re.sub(r'"[^"]*"|\\.', '~', f or '')
    return not re.search(r'[^~#0,.;\s+()€$£%KMBkmb-]' if dax else '[1-9]', s) and any(re.search(r'[0#]\.[0#]+,+(?![0#,])' if dax else r'\.[0#]+,+(?![0#,])|[0#],+(?![0#,.]|\Z)', x) for x in s.split(';'))


def lost(m, X):
    """The first format of a measure that says K or M and does not divide, or None."""
    words = lambda L: [x[1:-1].replace('""', '"') for x in L]; d = m.dynamic or ''
    if idle(m.format): return m.format
    return next((x for x in words(re.findall(r'"(?:[^"]|"")*"', d)) if idle(x, bool(re.search(r'\bformat\s*\(', d, re.I)))), None) or next((x for x in words([x for x in X if x[0] == '"']) if idle(x, True)), None)


def twice(w, kind, theme, plain, M):
    """The first measure that a visual divides twice, or None."""
    objects = w.get('objects') or {}; styles = theme.get('visualStyles') or {}
    def at(part, key, ref=None, v=None):      # what the visual says about all its fields, or about one
        for i in listed(objects.get(part)):
            s = i.get('selector'); x = (i.get('properties') or {}).get(key)
            if x is not None and (not s or s.get('id') == 'default' or ref and s.get('metadata') == ref): v = literal(x) or 'fx'
        return v
    def themed(part, key): return next((str(whole(q[key])) for k in (kind, '*') for c in (part, '*') for q in listed(inner(styles, k, '*', c)) if key in q), '1' if plain else '0')
    def bad(role, part, axis=False, key='labelDisplayUnits'):      # an axis writes with the format of its first measure
        every = listed(inner(w, 'query', 'queryState', role, 'projections'))
        for f in every[:1] if axis else every:
            m = M.measure.get(low(inner(f, 'field', 'Measure', 'Property')))
            if m and in_short(m) and at(part, key, f.get('queryRef'), themed(part, key)) in AGAIN: return m.name
    def on(part, key='show'): return at(part, key) != 'false'
    labels = at('labels', 'show') == 'true'
    if kind == 'card': return bad('Values', 'labels')
    if kind == 'cardVisual': return bad('Data', 'value') if on('value') else None
    if kind == 'gauge': return on('calloutValue') and bad('Y', 'calloutValue') or on('labels') and bad('Y', 'labels') or on('target') and bad('TargetValue', 'target') or None
    if kind == 'treemap': return bad('Values', 'labels') if labels else None
    if kind in ('pieChart', 'donutChart'): return bad('Y', 'labels') if on('labels') and re.search('data|both|all', at('labels', 'labelStyle') or '', re.I) else None
    if not AXES.search(kind) and kind != 'waterfallChart': return None
    return (on('valueAxis') and bad('Y', 'valueAxis', True) or on('valueAxis', 'secShow') and bad('Y2', 'valueAxis', True, 'secLabelDisplayUnits') or kind == 'scatterChart' and on('categoryAxis') and bad('X', 'categoryAxis', True)
            or labels and kind != 'scatterChart' and (bad('Y', 'labels') or bad('Y2', 'labels')) or None)


def colour(o): v = literal(inner(o, 'solid', 'color')); return v if v and HEX.match(v) else None
def light(h): r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)
def contrast(a, b): x, y = sorted((light(a), light(b)), reverse=True); return (x + .05) / (y + .05)


def label(v, n):
    w = v.get('visual') or {}; t = next((x for x in (literal(q.get('text')) for q in props(w, 'title')) if x), None)
    return f'{w.get("visualType")} "{t[:60]}"' if t else f'{w.get("visualType") or "group"} {n}'


def out_of_order(L):
    """The keyboard goes from the highest tabOrder to the lowest one, tested in Power BI Desktop. How many pairs go against the way we read."""
    pairs = back = 0; key = lambda t, k: t[k] if k < len(t) and t[k] is not None else -1
    for i, (a, t, m) in enumerate(L):
        for b, u, n in L[i + 1:]:
            if m != n: continue      # the menu can go before the page or after it
            h, small = min(a[3], b[3]) - max(a[1], b[1]), min(a[3] - a[1], b[3] - b[1]); w, thin = min(a[2], b[2]) - max(a[0], b[0]), min(a[2] - a[0], b[2] - b[0])
            dx, dy = 0 if abs(a[0] - b[0]) < 4 else a[0] - b[0], a[1] - b[1]; first = dx if h > small * .5 else dy if h <= small * .2 else 0
            if not first: continue
            pairs += 1
            if h <= small * .2 and w <= thin * .2 and dx * dy < 0: continue      # one is lower and to the left: by rows or by columns, both ways are good
            d = next((key(t, k) - key(u, k) for k in range(max(len(t), len(u))) if key(t, k) != key(u, k)), 0); back += d * first > 0
    return back, pairs


# ---------- the pages ----------
def check_pages(R, M, add, pages):
    F = R.files; order = listed((F.get('pages/pages.json') or {}).get('pageOrder')); ids, V, own, marks = {}, {}, {}, set(); fonts, typed = [], set(); phone = turns = dated = False; opened = with_data = 0
    for e in listed((F.get('reportExtensions.json') or {}).get('entities')): own.setdefault(e.get('name'), set()).update(m.get('name') for m in listed(e.get('measures')))
    for k, v in F.items():
        if m := re.match(r'pages/([^/]+)/page\.json$', k): ids[m[1]] = v; V.setdefault(m[1], {})
        if m := re.match(r'bookmarks/(.+)\.bookmark\.json$', k): marks.add(m[1])
    for k, v in F.items():
        m = re.match(r'pages/([^/]+)/visuals/([^/]+)/(visual|mobile)\.json$', k)
        if m and m[3] == 'mobile': phone = True
        elif m and m[1] in V: V[m[1]][v.get('name') or m[2]] = v
    if R.old: add('old-format', R.name)
    if not R.custom: add('theme', R.name)
    styles = R.theme.get('visualStyles') or {}; under = {}
    for kind, s in styles.items():
        for q in listed(inner(s, '*', 'background')):
            c = inner(q, 'color', 'solid', 'color')
            if isinstance(c, str) and HEX.match(c): under[kind] = c if q.get('show') is not False and not q.get('transparency') else None
    def titled(kind): return next((q['show'] for k in (kind, '*') for q in listed(inner(styles, k, '*', 'title')) if 'show' in q), True)
    def fresh(o):
        for n in walk(o):
            t = inner(n, 'Literal', 'Value')
            if any(isinstance(x, str) and FRESH.search(x) for x in (n.get('value'), inner(n, 'Measure', 'Property') or inner(n, 'Column', 'Property'))) or isinstance(t, str) and t[:1] == "'" and FRESH.search(t): return True
        return any(FRESH.search(t) and (t[0] == '"' or t[0] == '[' and low(column(t)) in M.measure) for m in measures_of(o) for t in lex(m.x))      # or inside a sentence that a measure writes
    memo = {}
    def measures_of(o): return [m for n in walk(o) for m in [M.measure.get(low(inner(n, 'Measure', 'Property')))] if m] if M else []
    def in_words(w): L = measures_of(w.get('query')); return bool(L) and not any('Aggregation' in n for n in walk(w.get('query'))) and all(Reader('', M, '', memo).field(None, m.name) == 'text' for m in L)      # a headline is not one more number
    for id in sorted(ids, key=lambda i: (order.index(i) if i in order else 10 ** 6, i)):
        page, vis = ids[id], V[id]; name = page.get('displayName') or id; W, H = page.get('width') or 1280, page.get('height') or 720; kind_of = page.get('type') or inner(page, 'pageBinding', 'type'); special = kind_of in ('Tooltip', 'Drillthrough'); seen = not special and page.get('visibility') != 'HiddenInViewMode'; opened += seen
        pages.append({'id': id, 'name': name, 'hidden': page.get('visibility') == 'HiddenInViewMode', 'special': kind_of if special else None})
        def say(rule, v=None, **args): add(rule, f'{name} / {label(vis[v], v)}' if v else name, args, {'page': id, 'visual': v})
        if re.match(r'(page|página|pagina|seite|duplicate of|duplicado de) ?\d*\b', name, re.I) and (re.fullmatch(r'\D+\d+', name) or re.match('dupli', name, re.I)): say('page-name')
        for i in listed(page.get('visualInteractions')):
            if i.get('source') not in vis or i.get('target') not in vis: say('dead-interaction', x=i.get('target') if i.get('source') in vis else i.get('source'))
        boxes, clear, tabs = [], set(), []; data = cards = filters = 0; back = False
        def spot(v, k=0):
            p, up = v.get('position') or {}, vis.get(v.get('parentGroupName')) if k < 9 else None; o = spot(up, k + 1) if up else (0, 0, False, [])
            return (p.get('x') or 0) + o[0], (p.get('y') or 0) + o[1], bool(v.get('isHidden')) or o[2], o[3] + [p.get('tabOrder')]
        for n, v in vis.items():
            w = v.get('visual') or {}; kind = w.get('visualType') or 'group'
            if kind == 'group': continue
            pos = v.get('position') or {}; x, y, gone, tab = spot(v); box = (x, y, x + (pos.get('width') or 0), y + (pos.get('height') or 0)); decor = kind in DECOR; wide, tall = box[2] - box[0], box[3] - box[1]
            out = max(-box[0], -box[1], box[2] - W, box[3] - H)
            if not gone and out > (30 if decor else 4): say('over-edge' if decor or out <= 16 else 'off-page', n, x=rounded(out))      # a picture may carry its shadow
            if M:
                def lost(o):
                    bad = []
                    for node in walk(o, 'selector'):
                        for part in ('Column', 'Measure'):
                            q = node.get(part); e = inner(q, 'Expression', 'SourceRef', 'Entity')
                            if e is None or not q.get('Property') or q['Property'] in own.get(e, ()): continue
                            k = low(q['Property'])
                            if (low(e) not in M.table and e not in own) if low(e) not in M.table else k not in M.column[low(e)] and k not in M.measure:
                                f = f'{e}[{q["Property"]}]'; bad += [f] if f not in bad else []
                    return bad
                held = v.get('filterConfig') or {}; asks = lost([inner(w, 'query', 'queryState'), [f for f in listed(held.get('filters')) if f.get('filter')]]); keeps = lost([inner(w, 'query', 'sortDefinition'), w.get('objects'), w.get('visualContainerObjects'), held])      # what a visual asks for is an error on the page. What stays in its format or its order is only a rest
                if kind != 'qnaVisual':
                    for f in asks: say('missing-field', n, f=f)
                for f in keeps:
                    if f not in asks: say('leftover-field', n, f=f)
            if M and not gone and (x := twice(w, kind, R.theme, inner(F.get('report.json'), 'settings', 'defaultDisplayUnitsToNone') is True, M)): say('units-twice', n, x=x)
            # what Microsoft takes away
            for k, rule in (('qnaVisual', 'qna-visual'), ('scriptVisual', 'r-visual'), ('pythonVisual', 'python-visual'), ('map', 'bing-map'), ('filledMap', 'bing-map')):
                if kind == k: say(rule, n)
            if kind in R.with_r: say('r-custom', n)
            # buttons and what they open. A button without a type goes back
            for q in props(w, 'visualLink'):
                if off(q): continue
                type = literal(q.get('type')) or ('' if q.get('type') else 'Back'); to = literal(q.get('navigationSection')) or literal(q.get('drillthroughSection')); mark = literal(q.get('bookmark'))
                if type == 'Qna': say('qna-button', n)
                back = back or type in ('Back', 'PageNavigation'); turns = turns or type in ('PageNavigation', 'Bookmark')
                if type in ('PageNavigation', 'Drillthrough'):
                    if to and to not in ids: say('dead-link', n, x=to)
                    if not q.get('navigationSection') and not q.get('drillthroughSection'): say('empty-link', n)
                if type == 'Bookmark':
                    if mark and mark not in marks: say('dead-mark', n, x=mark)
                    if not q.get('bookmark'): say('empty-link', n)
            if kind == 'pageNavigator': turns = back = True
            for q in props(w, 'visualTooltip'):
                to = literal(q.get('section'))
                if to and to not in ids and not off(q) and literal(q.get('type')) == 'Canvas': say('dead-tooltip', n, x=to)
            small = None
            for node in walk(w):
                f, c, s = literal(node.get('fontFamily')), colour(node), literal(node.get('fontSize')) or literal(node.get('textSize'))
                if f and (f := f.split(',')[0].strip('\'" ')) not in fonts: fonts.append(f)
                if c: typed.add(c.upper())
                if small is None and s and re.fullmatch(r'\d+(\.\d+)?|\.\d+', s) and 2 < float(s) < 9: small = whole(float(s))
            if small is not None: say('small-text', n, x=small)
            dated = dated or fresh(w); behind = props(w, 'background'); paper = next((colour(q.get('color')) for q in behind if not off(q) and colour(q.get('color')) and literal(q.get('transparency')) in ('0', '0.0', None)), None)
            if not paper and not decor and not any(behind): paper = under[kind] if under.get(kind) is not None else under.get('*')      # the theme decides
            if paper:
                for q in props(w, 'title', 'subTitle'):
                    c = colour(q.get('fontColor'))
                    if not off(q) and c and contrast(c, paper) < 4.5: say('contrast', n, x=f'{contrast(c, paper):.1f}')
            if not gone and (kind == 'actionButton' and any(not off(q) for q in props(w, 'visualLink')) or kind in SLICERS) and min(wide, tall) < 24: say('small-target', n, x=rounded(min(wide, tall)))
            told = any(q.get('altText') for q in props(w, 'general'))
            if not gone and (pos.get('tabOrder') if pos.get('tabOrder') is not None else -1) >= 0 and not (kind in ('shape', 'basicShape', 'image') and not told): tabs.append((box, tab, kind == 'pageNavigator' or any(not off(q) and literal(q.get('type')) == 'PageNavigation' for q in props(w, 'visualLink'))))
            if decor or special: continue
            if not gone:
                if kind in SLICERS: filters += 1
                else: data += 1; cards += kind in CARDS and not in_words(w)
            if not told and kind not in SLICERS and not gone: say('alt-text', n)
            if gone: continue
            if seen:
                with_data += 1
                if kind in ('pieChart', 'donutChart'): say('pie', n)
                if kind == 'gauge': say('gauge', n)
                paint = list(dict.fromkeys(c for c in (colour(q.get('fill')) for q in props(w, 'dataPoint')) if c)); tones = [light(c) for c in paint]; steps = lambda a: all(y - x < .03 for x, y in zip(a, a[1:]))
                if len(paint) > 4 and not steps(tones) and not steps(tones[::-1]): say('rainbow', n, n=len(paint))      # a scale from light to dark is fine
                q = inner(w, 'query', 'queryState') or {}; fields = lambda k: listed(inner(q, k, 'projections')); every = [f for k in q for f in fields(k)]; title = props(w, 'title'); text = next((t for t in (literal(t.get('text')) for t in title if not off(t)) if t), '')
                if re.match(r'(sum|count|average|suma|recuento|promedio) (of|de) ', text, re.I) or text.count(',') > 1: say('raw-title', n, x=text[:50])
                elif CHARTS.search(kind) and every and not any(off(t) or t.get('text') for t in title) and titled(kind) is not False: say('auto-title', n)
                if kind == 'tableEx' and len(fields('Values')) > 8: say('wide-table', n, n=len(fields('Values')))
                if any(inner(f, 'field', 'Aggregation') for f in every): say('implicit-measure', n)
                if BARS.search(kind):
                    s = next((s for s in (literal(t.get('start')) for t in props(w, 'valueAxis')) if s and re.fullmatch(r'-?[\d.]+', s) and float(s) > 0), None)
                    if s: say('cut-axis', n, x=whole(float(s)))
                if AXES.search(kind) and by_hand(w, BARS.search(kind)): say('typed-axis', n, x=by_hand(w, BARS.search(kind)))
                if fields('Y') and fields('Y2') and not any(literal(t.get('secShow')) == 'false' for t in props(w, 'valueAxis')): say('dual-axis', n)
            if not v.get('parentGroupName'):
                boxes.append((n, kind, box))
                if any(off(q) for q in behind): clear.add(n)
        for i, (n, _, a) in enumerate(boxes):
            for m, _, b in boxes[i + 1:]:
                w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                if w > 6 and h > 6 and .04 < (share := w * h / min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))) < .9: add('overlap', name, {'a': label(vis[n], n), 'b': label(vis[m], m), 'x': rounded(share * 100)}, {'page': id, 'visual': n, 'other': m})
        if kind_of == 'Drillthrough' and not back: say('no-way-back')
        if not seen: continue
        large = [b for n, _, b in boxes if n not in clear and (b[2] - b[0]) * (b[3] - b[1]) > W * H * .02 and b[3] - b[1] > 60]; near = sum(any(2 < abs(x[k] - y[k]) < 13 for y in large) for x in large for k in (0, 1))
        if near > 3: say('alignment', n=near)
        room = sum((b[2] - b[0]) * (b[3] - b[1]) for _, kind, b in boxes if kind == 'slicer') / (W * H)
        if room > .08: say('filter-space', x=rounded(room * 100))
        elif filters > 4: say('many-slicers', n=filters)
        if cards > 6: say('many-cards', n=cards)
        if data > 12: say('crowded', n=data)
        if len(tabs) > 4:
            wrong, pairs = out_of_order(tabs)
            if pairs and wrong / pairs > .2: say('tab-order', x=rounded(wrong / pairs * 100))
    if opened > 3 and not turns: add('no-menu', R.name, {'n': opened})
    if not phone and with_data: add('no-phone', R.name)
    if not dated and with_data and (not M or any(c.type == 'dateTime' for t in M.tables if not t.auto for c in t.columns)): add('no-date', R.name)      # a model without dates has nothing to say
    if len(fonts) > 3: add('fonts', R.name, {'n': len(fonts), 'x': ', '.join(fonts[:5])})
    if len(typed) > 24: add('colours', R.name, {'n': len(typed)})


# ---------- the list and the score ----------
def together(R):
    """Measures that share a chart or a table with a category. There, + 0 shows empty rows."""
    out = set()
    for k, v in R.files.items():
        w = v.get('visual') if k.endswith('visual.json') else None
        if not w or w.get('visualType') in CARDS: continue
        every = [f.get('field') or {} for r in (inner(w, 'query', 'queryState') or {}).values() for f in listed(inner(r, 'projections'))]
        if any('Column' in f or 'HierarchyLevel' in f for f in every): out |= {low(f['Measure'].get('Property')) for f in every if f.get('Measure')}
    return out


def check(R, M):
    """R: a report or None. M: its model or None."""
    rows, pages, once = [], [], set()
    def add(rule, where, args=None, spot=None):
        args = args or {}; k = (rule, where, args.get('f', ''), (spot or {}).get('visual'), (spot or {}).get('other'))
        if k in once: return
        once.add(k); rows.append({'level': RULES[rule]['level'], 'rule': rule, 'where': where, 'args': args, 'spot': spot})
    if M: check_model(M, add, together(R) if R else None)
    if R: check_pages(R, M, add, pages)
    times = {}
    for r in rows: times[r['rule']] = times.get(r['rule'], 0) + 1
    score = 1
    for r, k in times.items(): score *= 1 - COST[RULES[r]['level']] * min(1, .4 + .2 * k)
    left_out = [r for r in RULES if not (R or r in OF_MODEL) or not (M or r not in OF_MODEL) or r == 'units-twice' and not R]
    return {'score': rounded(score * 100), 'findings': rows, 'pages': pages, 'left_out': left_out}


# ---------- what is said ----------
SAY = {'en': {'soon': 'Stops working in 2027', 'bug': 'Broken', 'practice': 'To improve', 'polish': 'Details', 'of': 'of 100', 'fix': 'What to do', 'more': '... and {} more', 'none': 'Nothing to fix. This report passes every check.', 'shut': 'The model of a .pbix can not be read here, so {} checks were left out. In Power BI Desktop: File > Save as > Power BI project (.pbip).', 'far': 'This report reads its model from the service, so {} checks were left out.', 'report': 'Report', 'score': 'Score', 'pages': 'Pages', 'file': 'File', 'read': 'Model read', 'yes': 'yes', 'no': 'no', 'part': 'In {} of them the model could not be read, so {} checks were left out and their score is not comparable with the rest.', 'nothing': 'there is no Power BI report here', 'broken': 'could not be read'},
       'es': {'soon': 'Deja de funcionar en 2027', 'bug': 'Roto', 'practice': 'Por mejorar', 'polish': 'Detalles', 'of': 'de 100', 'fix': 'Qué hacer', 'more': '... y {} más', 'none': 'Nada que arreglar. Este informe pasa todas las comprobaciones.', 'shut': 'El modelo de un .pbix no se puede leer aquí, así que {} comprobaciones se quedan fuera. En Power BI Desktop: Archivo > Guardar como > Proyecto de Power BI (.pbip).', 'far': 'Este informe lee su modelo del servicio, así que {} comprobaciones se quedan fuera.', 'report': 'Informe', 'score': 'Nota', 'pages': 'Páginas', 'file': 'Archivo', 'read': 'Modelo leído', 'yes': 'sí', 'no': 'no', 'part': 'En {} de ellos no se ha podido leer el modelo: {} comprobaciones se quedan fuera y su nota no se compara con la del resto.', 'nothing': 'aquí no hay ningún informe de Power BI', 'broken': 'no se ha podido leer'}}


def line(r, lang):
    more = re.sub(r'\{(\w)\}', lambda m: str(r['args'].get(m[1], '')), RULES[r['rule']][lang].get('more') or ''); return r['where'] + (f': {more}' if more else '')


def groups(rows): out = {}; [out.setdefault(r['rule'], []).append(r) for r in rows]; return sorted(out.items(), key=lambda g: (LEVELS.index(g[1][0]['level']), -len(g[1])))


def written(one, lang, most=None, md=False):
    S = SAY[lang]; out = [f'{"# " if md else ""}{one["name"]}: {one["score"]} {S["of"]}', '']; level = None
    for rule, rows in groups(one['findings']):
        w = RULES[rule][lang]
        if rows[0]['level'] != level: level = rows[0]['level']; out += [f'{"## " if md else ""}{S[level]}', '']
        out += [f'{"### " if md else "  "}{w["name"]} ({len(rows)})', f'{"" if md else "    "}{w["why"]}', f'{"" if md else "    "}{S["fix"]}: {w["fix"]}']; show = rows[:most] if most else rows
        out += [f'{"" if md else "    "}- {line(r, lang)}' for r in show] + ([f'{"" if md else "    "}{S["more"].format(len(rows) - len(show))}'] if len(show) < len(rows) else []) + ['']
    if not one['findings']: out += [S['none'], '']
    if one['left_out']: out += [S['shut' if one['shut'] else 'far'].format(len(one['left_out'])), '']
    return '\n'.join(out)


def found_in(path):
    """The reports of a folder: each .pbix, .pbit and .zip, and each folder with a project."""
    path = pathlib.Path(path)
    if path.is_file(): return [path]
    boxes = [f for f in sorted(path.rglob('*')) if f.is_file() and BOX.search(f.name) and '.git' not in f.parts]; homes = sorted({f.parent for f in path.rglob('*.Report') if f.is_dir() and '.git' not in f.parts})
    return (homes or ([path] if not boxes else [])) + [f for f in boxes if not any(h in f.parents for h in homes)]


def limit(x):
    if x in LEVELS or (x.isdigit() and int(x) <= 100): return x
    raise argparse.ArgumentTypeError(f'it has to be {", ".join(LEVELS)} or a score from 0 to 100, not "{x}"')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('paths', nargs='+'); ap.add_argument('--lang', choices=('en', 'es'), default='en'); ap.add_argument('--report'); ap.add_argument('--json'); ap.add_argument('--csv'); ap.add_argument('--max', type=int, default=6); ap.add_argument('--fail-on', type=limit)
    a = ap.parse_args(); sys.stdout.reconfigure(encoding='utf-8', errors='replace'); S = SAY[a.lang]; done, bad = [], []
    for p in [f for x in a.paths for f in found_in(x)]:
        try: reports, models = open_all(p)
        except Exception as e: bad.append(p); print(f'{p}: {S["broken"]} ({type(e).__name__}: {e})', file=sys.stderr); continue
        if not reports and not models: bad.append(p); print(f'{p}: {S["nothing"]}', file=sys.stderr)
        done += [{'name': r.name, 'file': str(p), 'shut': r.shut, **check(r, r.model)} for r in reports] + ([] if reports else [{'name': m.name, 'file': str(p), 'shut': False, **check(None, m)} for m in models])
    if not done: sys.exit(2)
    many = lambda o, l: sum(r['level'] == l for r in o['findings']); done.sort(key=lambda o: (-many(o, 'soon'), o['score'], low(o['name'])))
    if len(done) == 1: print(written(done[0], a.lang, a.max))
    else:
        wide = min(44, max(len(o['name']) for o in done)); print(f'{S["report"]:<{wide}}  {S["score"]:>5}' + ''.join(f'  {S[l]:>{len(S[l])}}' for l in LEVELS))
        for o in done: print(f'{o["name"][:wide]:<{wide}}  {o["score"]:>5}' + ''.join(f'  {many(o, l) or "":>{len(S[l])}}' for l in LEVELS))
        half = [o for o in done if o['left_out']]
        if half: print('\n' + S['part'].format(len(half), max(len(o['left_out']) for o in half)))
    if a.report:
        table = [] if len(done) == 1 else [f'| {S["report"]} | {S["score"]} | ' + ' | '.join(S[l] for l in LEVELS) + ' |', '|---|' + '---:|' * (len(LEVELS) + 1), *(f'| {o["name"]} | {o["score"]} | ' + ' | '.join(str(many(o, l) or '') for l in LEVELS) + ' |' for o in done), '']
        pathlib.Path(a.report).write_text('\n'.join(table + [written(o, a.lang, md=True) for o in done]), encoding='utf-8')
    if a.json: pathlib.Path(a.json).write_text(json.dumps(done[0] if len(done) == 1 else done, ensure_ascii=False, indent=1), encoding='utf-8')
    if a.csv:
        with open(a.csv, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f, delimiter=';' if a.lang == 'es' else ','); w.writerow([S['report'], S['score'], *(S[l] for l in LEVELS), S['pages'], S['read'], S['file']]); w.writerows([o['name'], o['score'], *(many(o, l) for l in LEVELS), len(o['pages']), S['no' if o['left_out'] else 'yes'], o['file']] for o in done)
    if a.fail_on:
        worst = min(o['score'] for o in done); stop = worst < int(a.fail_on) if a.fail_on.isdigit() else any(many(o, l) for o in done for l in LEVELS[:LEVELS.index(a.fail_on) + 1])
        if stop or bad: sys.exit(1)


if __name__ == '__main__': main()
