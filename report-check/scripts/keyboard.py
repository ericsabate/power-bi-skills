"""Puts the visuals of each page in the order in which people read them, for those who use the Tab key or a screen reader.
Power BI goes from the highest tabOrder to the lowest one. A negative one stays out of the way, which is what Power BI Desktop writes for a picture hidden from the tab order.
usage: python keyboard.py <project, .Report folder or folder with several> [--page "Name of the page"]... [--look]     --look says the order and changes nothing"""
import argparse, json, pathlib, sys

STILL = {'image', 'shape', 'basicShape'}


def settings(v, group, name):
    for o in ((v.get('visual') or {}).get('visualContainerObjects') or {}).get(group) or []:
        x = (o.get('properties') or {}).get(name)
        if x is not None: return x


def literal(x): return (((x or {}).get('expr') or {}).get('Literal') or {}).get('Value') if isinstance(x, dict) else None


def opens(v): return tuple(literal(settings(v, 'visualLink', k)) for k in ('type', 'navigationSection', 'bookmark', 'webUrl')) if literal(settings(v, 'visualLink', 'show')) == 'true' else None
def silent(v): alt = settings(v, 'general', 'altText'); return (v.get('visual') or {}).get('visualType') in STILL and (alt is None or literal(alt) in ("''", ''))


def decorations(level):
    """Pictures and shapes without a text say nothing, so the keyboard can go past them. One that opens something stays, unless a button with a name opens the same."""
    named = {opens(v) for v in level if not silent(v)}; return {v['name'] for v in level if silent(v) and (opens(v) is None or opens(v) in named)}


def box(v): p = v.get('position') or {}; x, y = p.get('x') or 0, p.get('y') or 0; return x, y, x + (p.get('width') or 0), y + (p.get('height') or 0)
def area(b): return (b[2] - b[0]) * (b[3] - b[1])
def inside(a, b): return a[0] >= b[0] - 3 and a[1] >= b[1] - 3 and a[2] <= b[2] + 3 and a[3] <= b[3] + 3


def rows(things):
    """Top to bottom and, in each row, left to right. things: [(box, thing)]"""
    left, out = sorted(things, key=lambda t: (t[0][1], t[0][0])), []
    while left:
        a = left[0][0]; line = [t for t in left if t is left[0] or min(t[0][3], a[3]) - max(t[0][1], a[1]) > .5 * min(t[0][3] - t[0][1], a[3] - a[1])]
        out += sorted(line, key=lambda t: (t[0][0], t[0][1])); left = [t for t in left if t not in line]
    return out


def cut(things, k):
    """The parts that a straight empty line separates. k: 1 for bands, 0 for columns."""
    L = sorted(things, key=lambda t: (t[0][k], t[0][1 - k])); parts, end = [[L[0]]], L[0][0][k + 2]
    for t in L[1:]:
        parts.append([t]) if t[0][k] >= end - 4 else parts[-1].append(t); end = max(end, t[0][k + 2])
    return parts


def sweep(things):
    """Bands from top to bottom. If there are none, the first block of columns that can be read by bands, and then the rest."""
    if len(things) < 2: return things
    P = cut(things, 1)
    if len(P) > 1: return [t for p in P for t in sweep(p)]
    P = cut(things, 0)
    if len(P) < 2: return rows(things)
    n = max((i for i in range(1, len(P)) if len(cut(sum(P[:i], []), 1)) > 1), default=1); return sweep(sum(P[:n], [])) + sweep(sum(P[n:], []))


def menu(v): return v['name'].startswith('nav_') or (v.get('visual') or {}).get('visualType') == 'pageNavigator'
def height(v): return (v.get('position') or {}).get('z') or 0


def reading(level):
    """The visuals of a page, or of a group, in order. The logo and the menu go first. What lies on a card, or on a chart, is read with it: a title before its chart, a note after it."""
    whole = max((box(v)[2] for v in level), default=0) * max((box(v)[3] for v in level), default=0); mute = decorations(level); body = [v for v in level if v['name'] != 'brand' and not menu(v)]; on = {}
    under = sorted((v for v in body if v['name'] not in mute or area(box(v)) < .45 * whole), key=lambda v: area(box(v)))
    for v in body:
        b = box(v); u = next((u for u in under if u is not v and inside(b, box(u)) and area(box(u)) > 1.2 * area(b) and (u['name'] in mute or height(u) < height(v))), None); on.setdefault(u and u['name'], []).append((b, v))
    def read(at):
        out = []
        for b, v in sweep([(b, v) for b, v in on.get(at, []) if v['name'] not in mute or v['name'] in on]):
            top = b[1] + (b[3] - b[1]) / 3; kids = [(c, t) for c, _, t in read(v['name'])]; first = [x for c, t in kids if (c[1] + c[3]) / 2 < top for x in t]; last = [x for c, t in kids if (c[1] + c[3]) / 2 >= top for x in t]
            out.append((b, v, [v] + first + last if v['name'] in mute else first + [v] + last))
        return out
    return [v for v in level if v['name'] == 'brand'] + sorted((v for v in level if menu(v)), key=height) + [x for _, _, t in read(None) for x in t] + [v for v in body if v['name'] in mute and v['name'] not in on]


def order(page):
    """page: folder of the page. Gives [(file, visual, number)] and the names in reading order."""
    files = {}
    for f in sorted(page.glob('visuals/*/visual.json')): v = json.loads(f.read_text(encoding='utf-8-sig')); v.setdefault('name', f.parent.name); files[v['name']] = (f, v)
    levels = {}
    for _, v in files.values(): up = v.get('parentGroupName'); levels.setdefault(up if up in files else None, []).append(v)
    number, said = {}, []
    def go(at):
        L, mute = reading(levels.get(at, [])), decorations(levels.get(at, [])); read = [v for v in L if v['name'] not in mute]
        number.update({v['name']: (len(read) - i) * 1000 for i, v in enumerate(read)} | {v['name']: -(i + 1) * 1000 for i, v in enumerate(v for v in L if v['name'] in mute)})
        for v in read: said.append(v['name']) if 'visualGroup' not in v else go(v['name'])
    go(None); return [(f, v, number[n]) for n, (f, v) in files.items() if n in number], said


def called(v):
    """How a person would call it: its title, its text, its fields or its type."""
    w = v.get('visual') or {}; o = w.get('objects') or {}; kind = w.get('visualType') or 'group'; plain = lambda x: (literal(x) or '').strip("'").replace("''", "'")
    found = [plain(settings(v, 'title', 'text')), *(plain((q.get('properties') or {}).get('text')) for q in o.get('text') or []), ' '.join(r.get('value') or '' for q in o.get('general') or [] for p in (q.get('properties') or {}).get('paragraphs') or [] for r in p.get('textRuns') or []),
             (v.get('visualGroup') or {}).get('displayName') or '', ', '.join(q.get('displayName') or q.get('nativeQueryRef') or q.get('queryRef') or '' for r in ((w.get('query') or {}).get('queryState') or {}).values() for q in r.get('projections') or []), plain(settings(v, 'general', 'altText'))]
    t = ' '.join(next((x for x in found if x.strip()), '').split()); return f'{t[:57] + "..." if len(t) > 60 else t} ({kind})' if t else kind


def keyboard(report, pages=None, look=False):
    """Writes the order of every page, or only of the pages asked for (folder name or title). Gives {title: (visuals changed, order)}. With look, nothing is written and the order comes with the names that people see."""
    out = {}
    for page in sorted(p.parent for p in (pathlib.Path(report) / 'definition/pages').glob('*/page.json')):
        title = json.loads((page / 'page.json').read_text(encoding='utf-8-sig')).get('displayName') or page.name
        if pages and page.name not in pages and title not in pages: continue
        todo, said = order(page); moved = 0
        for f, v, n in todo:
            if v['position'].get('tabOrder') == n: continue
            v['position']['tabOrder'] = n; moved += 1
            if not look: f.write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding='utf-8', newline='\n')
        if look: names = {v['name']: called(v) for _, v, _ in todo}; said = [names.get(n, n) for n in said]
        out[title] = (moved, said)
    return out


def reports(path):
    path = pathlib.Path(path); path = path.parent if path.is_file() else path
    return [path] if (path / 'definition/pages').is_dir() else sorted(p.parents[1] for p in path.rglob('definition/pages') if p.is_dir())


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0]); a.add_argument('path'); a.add_argument('--page', action='append'); a.add_argument('--look', action='store_true'); o = a.parse_args()
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    R = reports(o.path)
    if not R: sys.exit(f'{o.path}: there is no report in the PBIR format here. In Power BI Desktop: File > Save as > Power BI project.')
    for r in R:
        done = keyboard(r, o.page, o.look)
        if not done: sys.exit(f'{r.name}: there is no page called {", ".join(o.page)}.')
        for title, (moved, said) in done.items():
            print(f'{r.name[:-7] if r.name.endswith(".Report") else r.name} / {title}: {moved} {"would change" if o.look else "changed"}')
            if o.look: print(''.join(f'  {i:>2}. {n}\n' for i, n in enumerate(said, 1)))
