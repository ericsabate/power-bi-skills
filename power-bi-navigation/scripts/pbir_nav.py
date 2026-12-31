#!/usr/bin/env python3
"""Adds navigation to a Power BI report saved as PBIP (PBIR format). Python 3.9+, no packages needed.

  python pbir_nav.py inspect "Sales.Report"
  python pbir_nav.py apply   "Sales.Report" --style sidebar --title "Sales" [--filters "Date.Year,Region.Region"]
  python pbir_nav.py remove  "Sales.Report"

Everything it creates is named nav_*, so it can be updated or removed without touching your visuals.
"""
import argparse, json, pathlib, re, shutil, sys

SC = 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/'
STYLES = ('sidebar', 'tree', 'rail', 'tabs', 'dock')
ICONS = {  # 24 x 24, drawn with strokes
    'home': '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>',
    'chart': '<path d="M4 20V4M4 20h16M8 16v-4M12 16V8M16 16v-6"/>',
    'table': '<path d="M4 5h16v14H4zM4 10h16M4 14.5h16M10 10v9"/>',
    'box': '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
    'people': '<path d="M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c0-4 3-6 6.5-6s6.5 2 6.5 6M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.5c2.2.8 3.5 2.7 3.5 5.5"/>',
    'map': '<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    'calendar': '<path d="M4 6h16v14H4zM4 10.5h16M8 3.5V7M16 3.5V7"/>',
    'truck': '<path d="M2 6h12v10H2zM14 10h4l4 3.5V16h-8z"/><circle cx="7" cy="17.5" r="2"/><circle cx="17.5" cy="17.5" r="2"/>',
    'money': '<circle cx="12" cy="12" r="8.5"/><path d="M15.5 8.7a4.5 4.5 0 1 0 0 6.6M7 11h6M7 13.5h5.5"/>',
    'target': '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r=".8"/>',
    'settings': '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    'help': '<circle cx="12" cy="12" r="8.5"/><path d="M9.7 9.5a2.4 2.4 0 1 1 3.4 2.2c-.8.4-1.1.9-1.1 1.8M12 16.5v.2"/>',
    'page': '<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"/>',
    'menu': '<path d="M4 7h16M4 12h16M4 17h16"/>', 'close': '<path d="M6 6l12 12M18 6L6 18"/>', 'filter': '<path d="M4 5h16l-6.2 7.5V19l-3.6-2v-4.5z"/>',
}
WORDS = [('home', 'home|inicio|start|welcome|portada|cover'), ('help', 'guide|help|about|info|ayuda|gu[ií]a'), ('settings', 'assumption|setting|supuesto|param|config'),
         ('money', 'p&l|profit|loss|financ|margin|cost|budget|resultado|cuenta|coste|presupuesto|cash'), ('truck', 'logist|deliver|shipping|transport|env[ií]o'),
         ('box', 'product|stock|inventor|sku|item|art[ií]culo'), ('people', 'customer|client|employee|people|hr|team|equipo|persona'), ('map', 'region|map|store|country|territor|tienda|zona'),
         ('calendar', 'month|week|day|calendar|trend|mes|tendencia'), ('target', 'goal|target|objetivo|kpi|scorecard'), ('table', 'detail|table|list|data|detalle|tabla'), ('chart', 'overview|summary|sales|perform|dashboard|resumen|ventas|general')]

L = lambda v: {'expr': {'Literal': {'Value': v}}}
Q = lambda s: L("'" + str(s).replace("'", "''") + "'")
C = lambda h: {'solid': {'color': Q(h)}}
D = lambda n: L(f'{n}D')

def luminance(h):
    r = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in r]
    return .2126 * r[0] + .7152 * r[1] + .0722 * r[2]
def contrast(a, b):
    a, b = sorted((luminance(a), luminance(b)), reverse=True)
    return (a + .05) / (b + .05)
def pick_icon(name):
    return next((i for i, w in WORDS if re.search(rf'\b({w})', name, re.I)), 'page')
def icon(name, x, y, color, size=20, opacity=1):
    return f'<g transform="translate({x} {y}) scale({size / 24})" fill="none" stroke="{color}" stroke-opacity="{opacity}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>'

class Report:
    def __init__(self, path):
        self.root = pathlib.Path(path); self.d = self.root / 'definition'
        if not (self.d / 'pages' / 'pages.json').exists():
            sys.exit(f'{path}: no definition/pages/pages.json here. Point to the .Report folder of a PBIP saved in the enhanced format (PBIR).')
        self.meta = self.read(self.d / 'pages/pages.json')
        self.pages = {p: self.read(self.d / 'pages' / p / 'page.json') for p in self.meta['pageOrder']}
        self.report = self.read(self.d / 'report.json')
        vis = [json.loads(f.read_text(encoding='utf-8-sig')) for f in self.d.glob('pages/*/visuals/*/visual.json')]
        self.schema = max((v['$schema'] for v in vis), default=SC + 'visualContainer/2.4.0/schema.json'); self.fronts = {}; self.mine = ''   # start of the names of the pictures, for another program that uses this one
    read = staticmethod(lambda f: json.loads(f.read_text(encoding='utf-8-sig')))
    def save(self, f, o):
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(o, indent=2, ensure_ascii=False), encoding='utf8', newline='\n')
    def visible(self):
        return [p for p, d in self.pages.items() if d.get('visibility') != 'HiddenInViewMode' and d.get('type') not in ('Tooltip', 'Drillthrough')]
    def visuals(self, page):
        return {f: self.read(f) for f in sorted((self.d / 'pages' / page / 'visuals').glob('*/visual.json'))}
    def theme(self):
        for pk in self.report.get('resourcePackages', []):
            for i in pk.get('items', []):
                if i['type'] == 'CustomTheme':
                    f = self.root / 'StaticResources' / pk['name'] / i['path']
                    if f.exists(): return self.read(f)
        return {}
    def front(self, page):
        if page not in self.fronts: self.fronts[page] = 100000 + max((v['position'].get('tabOrder') or 0 for v in self.visuals(page).values() if not v['name'].startswith('nav_') and 'parentGroupName' not in v), default=0)
        return self.fronts[page]
    def add_image(self, name, svg):
        name = self.mine + name
        (self.root / 'StaticResources/RegisteredResources').mkdir(parents=True, exist_ok=True)
        (self.root / 'StaticResources/RegisteredResources' / name).write_text(svg, encoding='utf8', newline='\n')
        pk = next((p for p in self.report.setdefault('resourcePackages', []) if p['name'] == 'RegisteredResources'), None)
        if not pk: pk = {'name': 'RegisteredResources', 'type': 'RegisteredResources', 'items': []}; self.report['resourcePackages'].append(pk)
        if not any(i['name'] == name for i in pk['items']): pk['items'].append({'name': name, 'path': name, 'type': 'Image'})
    def add_visual(self, page, name, typ, box, z, objects=None, vco=None, hidden=False, query=None, extra=None):
        base = {'background': [{'properties': {'show': L('false')}}], 'dropShadow': [{'properties': {'show': L('false')}}], 'border': [{'properties': {'show': L('false')}}], 'title': [{'properties': {'show': L('false')}}],
                'padding': [{'properties': {k: D(0) for k in ('top', 'bottom', 'left', 'right')}}]}
        x, y, w, h = box; alt = ((((vco or {}).get('general') or [{}])[0].get('properties', {}).get('altText') or {}).get('expr') or {}).get('Literal', {}).get('Value', "''")
        tab = -z if typ == 'image' and alt == "''" else self.front(page) - z      # the Tab key goes from the highest number to the lowest one: first the menu, then the page. A picture without a text stays out
        v = {'$schema': self.schema, 'name': name, 'position': {'x': x, 'y': y, 'z': z, 'width': w, 'height': h, 'tabOrder': tab},
             'visual': {'visualType': typ, **({'query': query} if query else {}), 'objects': objects or {}, 'visualContainerObjects': {**base, **(vco or {})}, **(extra or {}), 'drillFilterOtherVisuals': True}}
        if hidden: v['isHidden'] = True
        self.save(self.d / 'pages' / page / 'visuals' / name / 'visual.json', v); return name
    def add_bookmark(self, name, label, page, show, hide):
        f = self.d / 'bookmarks/bookmarks.json'
        idx = self.read(f) if f.exists() else {'$schema': SC + 'bookmarksMetadata/1.0.0/schema.json', 'items': []}
        if not any(i['name'] == name for i in idx['items']): idx['items'].append({'name': name})
        self.save(f, idx)
        state = {**{v: {'singleVisual': {}} for v in show}, **{v: {'singleVisual': {'display': {'mode': 'hidden'}}} for v in hide}}
        self.save(self.d / 'bookmarks' / f'{name}.bookmark.json', {'$schema': SC + 'bookmark/2.1.0/schema.json', 'displayName': label, 'name': name,
            'options': {'targetVisualNames': list(show) + list(hide), 'suppressData': True, 'suppressDisplay': False, 'suppressActiveSection': True, 'applyOnlyToTargetVisuals': True},
            'explorationState': {'version': '1.3', 'activeSection': page, 'sections': {page: {'visualContainers': state}}}})
    def one_panel(self):
        """Opening a panel closes the others of the page: menu, filters and help never overlap."""
        for p in self.pages:
            layers = [v['name'] for v in self.visuals(p).values() if v.get('isHidden') and v['name'].startswith('nav_')]
            for f in (self.d / 'bookmarks').glob('nav_*.bookmark.json'):
                b = self.read(f); x = b['explorationState']
                if x['activeSection'] != p: continue
                state = x['sections'][p]['visualContainers']
                for n in layers: state.setdefault(n, {'singleVisual': {'display': {'mode': 'hidden'}}})
                b['options']['targetVisualNames'] = list(state); self.save(f, b)
    def finish(self):
        self.one_panel()
        self.save(self.d / 'report.json', self.report)
        for p, d in self.pages.items():
            if 'visualInteractions' in d:   # one that names a visual that is not on the page stops the page from loading
                have = {v['name'] for v in self.visuals(p).values()}; d['visualInteractions'] = [i for i in d['visualInteractions'] if i['source'] in have and i['target'] in have]
                if not d['visualInteractions']: del d['visualInteractions']
            self.save(self.d / 'pages' / p / 'page.json', d)

# ---------- building blocks ----------
def link(kind, target=None, tip=None):
    p = {'show': L('true'), 'type': Q(kind)}
    if kind == 'PageNavigation': p['navigationSection'] = Q(target)
    if kind == 'Bookmark': p['bookmark'] = Q(target)
    if tip: p['tooltip'] = Q(tip)
    return {'visualLink': [{'properties': p}]}
def states(show, **by):
    return [{'properties': {'show': L('true' if show else 'false')}}] + [{'properties': p, 'selector': {'id': s}} for s, p in by.items()]
def button(r, page, name, box, z, label, action, fg, fill=None, hover=None, size=11, align='center', hidden=False, bold=False, alt=None, radius=10, pad=0):
    txt = {'text': Q(label), 'fontSize': D(size), 'fontColor': C(fg), 'horizontalAlignment': Q(align), 'fontFamily': Q('Segoe UI Semibold' if bold else 'Segoe UI'), 'leftMargin': D(pad), 'rightMargin': D(0), 'topMargin': D(0), 'bottomMargin': D(0)}
    o = {'text': states(bool(label), default=txt), 'icon': states(False, default={'placement': Q('left')}),
         'fill': states(True, default={'fillColor': C(fill or '#FFFFFF'), 'transparency': D(0 if fill else 100)}, hover={'fillColor': C(hover or fill or '#FFFFFF'), 'transparency': D(0 if hover else (0 if fill else 88))}),
         'outline': [{'properties': {'show': L('false')}}],
         'shape': [{'properties': {'tileShape': Q('rectangleRounded'), 'roundEdge': L(f'{radius}L')}}, {'properties': {'tileShape': Q('rectangleRounded'), 'roundEdge': L(f'{radius}L')}, 'selector': {'id': 'default'}}]}
    return r.add_visual(page, name, 'actionButton', box, z, o, {**action, 'general': [{'properties': {'altText': Q(alt or label)}}]}, hidden)
def picture(r, page, name, box, z, item, alt='', action=None, hidden=False):
    return r.add_visual(page, name, 'image', box, z, {'general': [{'properties': {'imageUrl': {'expr': {'ResourcePackageItem': {'PackageName': 'RegisteredResources', 'PackageType': 1, 'ItemName': r.mine + item}}}}}]},
                        {**(action or {}), 'general': [{'properties': {'altText': Q(alt)}}]}, hidden)
def logo_svg(x, y, s, fg, bg, letter):
    return f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="9" fill="{fg}"/><text x="{x + s / 2}" y="{y + s * .69}" text-anchor="middle" font-family="Segoe UI Semibold,Segoe UI,Arial" font-size="{s * .52}" fill="{bg}">{letter}</text>'
esc = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;')

def mix(a, b, k):
    """Colour a with a share k of colour b."""
    p = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x + (y - x) * k):02X}' for x, y in zip(p(a), p(b)))
FONT, BOLD = 'font-family="Segoe UI,Arial"', 'font-family="Segoe UI Semibold,Segoe UI,Arial"'
GAP = 12   # space between the menu and the edge of the page
def grouped(o):
    """[(label or '', [(page, name, icon)])]. Pages that are in no group go first."""
    by = {p: (p, l, i) for p, l, i in o['items']}; used = {p for _, ps in o.get('groups') or [] for p in ps}
    rest = [i for i in o['items'] if i[0] not in used]
    return ([('', rest)] if rest else []) + [(g, [by[p] for p in ps if p in by]) for g, ps in o.get('groups') or []]
def spots(o, top, step=42, label=30):
    """Where each item and each group label goes: ({page: y}, [(label, y)], end)."""
    y, at, heads = top, {}, []
    for g, its in grouped(o):
        if g: y += 10; heads.append((g, y + 15)); y += label - 6
        for p, _, _ in its: at[p] = y; y += step
    return at, heads, y
def card(o, x, y, w, h, r=18):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{o["bar"]}"/><rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="{o["fg"]}" stroke-opacity=".09"/>'
def add_menu(r, page, style, o, z=20000):
    """One floating menu on one page. Returns the space it uses: (left, top)."""
    items = o['items']; n = len(items); W, H = r.pages[page]['width'], r.pages[page]['height']; dark, fg, act, on = o['bar'], o['fg'], o['active'], o['on']
    key = re.sub(r'\W', '', page)[:24]; soft = mix(dark, fg, .13); mark = act if contrast(act, soft) >= 3 else fg
    svg = lambda w, h, body: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{body}</svg>'
    if style == 'tabs':
        h = 52; name = f'nav_tabs_{W}.svg'
        r.add_image(name, svg(W, h + GAP, card(o, GAP, GAP, W - 2 * GAP, h, 16) + o['art'] + (o.get('logo') or logo_svg(GAP + 10, GAP + 9, 34, act, on, esc(o['title'][:1]))) + f'<text x="{GAP + 56}" y="{GAP + 32}" {BOLD} font-size="16" fill="{fg}">{esc(o["title"])}</text>'))
        picture(r, page, 'nav_bar', (0, 0, W, h + GAP), z, name, o['title'])
        w = o.get('tab') or max(96, max(len(l) for _, l, _ in items) * 8 + 34); x = W - GAP - 8 - n * w - (n - 1) * 4 - o.get('right', 0)
        for i, (p, label, _) in enumerate(items):
            button(r, page, f'nav_item{i + 1}', (x + i * (w + 4), GAP + 8, w, 36), z + 10 + i, label, link('PageNavigation', p, label), fg, soft if p == page else None, hover=mix(dark, fg, .2) if p == page else None, bold=p == page)
        return 0, h + GAP
    if style == 'dock':   # a floating bar at the foot of the page: icon and short name
        w = o.get('tab') or max(84, max(len(l) for _, l, _ in items) * 7 + 22); h = 58; full = n * w + (n - 1) * 4 + 16; x = round((W - full) / 2); y = H - h - GAP; name = f'nav_dock_{W}.svg'
        r.add_image(name, svg(full + 48, h + 40, f'<defs><filter id="s" x="-20%" y="-40%" width="140%" height="200%"><feGaussianBlur stdDeviation="9"/></filter></defs><rect x="30" y="14" width="{full - 12}" height="{h}" rx="20" fill="#000" fill-opacity=".28" filter="url(#s)"/>' + card(o, 24, 8, full, h, 20)))
        picture(r, page, 'nav_bar', (x - 24, y - 8, full + 48, h + 40), z, name, o['title'])
        for i, (p, label, ic) in enumerate(items):
            bx = x + 8 + i * (w + 4); now = p == page; tint = mark if now else fg
            button(r, page, f'nav_item{i + 1}', (bx, y + 7, w, h - 14), z + 10 + i * 3, '', link('PageNavigation', p, label), fg, soft if now else None, hover=mix(dark, fg, .2) if now else None, alt=label, radius=13)
            nm = f'nav_dock_{ic}{"_now" if now else ""}_{i + 1}.svg'; r.add_image(nm, svg(w, h - 14, icon(ic, w / 2 - 10, 5, tint) + f'<text x="{w / 2}" y="38" text-anchor="middle" {BOLD if now else FONT} font-size="11.5" fill="{fg}">{esc(label)}</text>'))
            picture(r, page, f'nav_label{i + 1}', (bx, y + 7, w, h - 14), z + 11 + i * 3, nm, '', link('PageNavigation', p, label))
        return 0, 0
    wide = o.get('wide', 224); size = 38; ix = GAP + 12; top = GAP + 84
    at, heads, end = spots(o, top); inset = {p: 22 if style == 'tree' and g else 0 for g, its in grouped(o) for p, _, _ in its}
    branch = ''.join(f'<path d="M{ix + 18} {at[its[0][0]] - 2}V{at[its[-1][0]] + 9}' + ''.join(f'M{ix + 18} {at[p] + 9}q0 10 10 10' for p, _, _ in its) + f'" fill="none" stroke="{fg}" stroke-opacity=".3" stroke-width="1.5"/>' for g, its in grouped(o) if g and its) if style == 'tree' else ''
    labels = ''.join(f'<text x="{ix + 10}" y="{y}" {FONT} font-size="11.5" fill="{fg}" fill-opacity=".66">{esc(g)}</text>' for g, y in heads)
    icons = lambda dx=0: ''.join(icon(ic, ix + 9 + dx + inset[p], at[p] + 9, fg, opacity=.86) for p, _, ic in items)
    brand = (o.get('logo') or logo_svg(ix + 2, GAP + 20, 36, act, on, esc(o['title'][:1]))) + f'<text x="{ix + 50}" y="{GAP + (36 if o["sub"] else 44)}" {BOLD} font-size="15" fill="{fg}">{esc(o["title"])}</text><text x="{ix + 50}" y="{GAP + 53}" {FONT} font-size="11.5" fill="{fg}" fill-opacity=".72">{esc(o["sub"])}</text>'
    def names(prefix, dx, zz, hidden=False):
        made = []
        for i, (p, label, ic) in enumerate(items):
            now = p == page
            made.append(button(r, page, f'{prefix}item{i + 1}', (ix + dx + inset[p], at[p], wide - 24 - inset[p], size), zz + i, label, link('PageNavigation', p, label), fg, soft if now else None, hover=mix(dark, fg, .2) if now else None, align='left', bold=now, pad=40, hidden=hidden))
            if now:   # the button of the current page covers the icon of the bar, so draw it again on top
                r.add_image(f'nav_now_{ic}.svg', svg(20, 20, icon(ic, 0, 0, mark)))
                made.append(picture(r, page, f'{prefix}active', (ix + dx + 9 + inset[p], at[p] + 9, 20, 20), zz + 50, f'nav_now_{ic}.svg', '', link('PageNavigation', p), hidden=hidden))
        return made
    if style in ('sidebar', 'tree'):
        name = f'nav_{style}_{H}.svg'
        r.add_image(name, svg(wide + GAP, H, card(o, GAP, GAP, wide, H - 2 * GAP) + o['art'] + brand + labels + branch + icons()))
        picture(r, page, 'nav_bar', (0, 0, wide + GAP, H), z, name, o['title']); names('nav_', 0, z + 10)
        o['end'] = end
        return wide + GAP, 0
    # rail: a thin bar with icons that opens a labelled menu with two bookmarks
    thin = 58; name = f'nav_rail_{H}.svg'; op, cl = f'nav_{key}_open', f'nav_{key}_close'; bx = GAP + 10
    r.add_image(name, svg(thin + GAP, H, card(o, GAP, GAP, thin, H - 2 * GAP) + icon('menu', bx + 8, GAP + 27, fg, 22) + ''.join(icon(ic, bx + 9, at[p] + 9, fg, opacity=.86) for p, _, ic in items) + ''.join(f'<path d="M{GAP + 20} {y - 5}h18" stroke="{fg}" stroke-opacity=".25"/>' for _, y in heads)))
    picture(r, page, 'nav_bar', (0, 0, thin + GAP, H), z, name, o['title'])
    button(r, page, 'nav_openbtn', (bx, GAP + 19, 38, 38), z + 5, '', link('Bookmark', op, o['t_open']), fg, alt=o['t_open'])
    for i, (p, label, ic) in enumerate(items):
        button(r, page, f'nav_item{i + 1}', (bx, at[p], size, size), z + 10 + i, '', link('PageNavigation', p, label), fg, soft if p == page else None, alt=label)
        if p == page:
            r.add_image(f'nav_now_{ic}.svg', svg(20, 20, icon(ic, 0, 0, mark))); picture(r, page, 'nav_active', (bx + 9, at[p] + 9, 20, 20), z + 60, f'nav_now_{ic}.svg', label)
    shadow = f'<defs><filter id="s" x="-20%" width="150%"><feGaussianBlur stdDeviation="14"/></filter></defs><rect x="{GAP + 6}" y="{GAP + 14}" width="{wide}" height="{H - 2 * GAP - 8}" rx="18" fill="#000" fill-opacity=".34" filter="url(#s)"/>'
    r.add_image(f'nav_open_{H}.svg', svg(wide + GAP + 48, H, shadow + card(o, GAP, GAP, wide, H - 2 * GAP) + o['art'] + icon('close', ix + 8, GAP + 27, fg, 22) + f'<text x="{ix + 46}" y="{GAP + 44}" {BOLD} font-size="15" fill="{fg}">{esc(o["title"])}</text>' + labels + icons()))
    big = [picture(r, page, 'nav_open_bar', (0, 0, wide + GAP + 48, H), z + 100, f'nav_open_{H}.svg', o['title'], hidden=True),
           button(r, page, 'nav_open_close', (ix, GAP + 19, 38, 38), z + 101, '', link('Bookmark', cl, o['t_close']), fg, alt=o['t_close'], hidden=True)] + names('nav_open_', 0, z + 110, True)
    r.add_bookmark(op, f'{o["t_open"]}: {r.pages[page]["displayName"]}', page, big, []); r.add_bookmark(cl, f'{o["t_close"]}: {r.pages[page]["displayName"]}', page, [], big)
    return thin + GAP, 0

def add_drawer(r, page, o, fields, btn, z=40000):
    """A Filters button and a panel that slides over the right side. fields: [(table, column, label)]"""
    W, H = r.pages[page]['width'], r.pages[page]['height']
    rows = max(1, int((H - 176) // 78)); cols = -(-len(fields) // rows); rows = -(-len(fields) // cols); pw = 24 + 276 * cols   # as many columns as it takes: a long list would fall off the page
    key = re.sub(r'\W', '', page)[:24]; card, ink, mut = o['card'], o['ink'], o['mut']
    op, cl = f'nav_{key}_filters', f'nav_{key}_filters_close'
    pic = f'nav_drawer_{H}_{len(fields)}.svg'; names = ''.join(f'<text x="{52 + i // rows * 276}" y="{94 + i % rows * 78}" font-family="Segoe UI,Arial" font-size="13" fill="{mut}">{esc(l)}</text>' for i, (_, _, l) in enumerate(fields))
    r.add_image(pic, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {pw + 28} {H}"><defs><linearGradient id="s"><stop stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".18"/></linearGradient></defs><rect width="28" height="{H}" fill="url(#s)"/><rect x="28" width="{pw}" height="{H}" fill="{card}"/><text x="52" y="46" font-family="Segoe UI Semibold,Segoe UI,Arial" font-size="20" fill="{ink}">{esc(o["t_filters"])}</text>{names}{icon("close", pw - 20, 28, ink, 22)}</svg>')
    r.add_image('nav_filter.svg', f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">{icon("filter", 0, 0, ink)}</svg>')
    x, y, w, h = btn
    button(r, page, 'nav_filterbtn', btn, z, o['t_filters'], link('Bookmark', op, o['t_filters']), ink, card, o['hover'], align='left', pad=40, bold=True)
    picture(r, page, 'nav_filtericon', (x + 14, y + (h - 18) / 2, 18, 18), z + 1, 'nav_filter.svg', '', link('Bookmark', op, o['t_filters']))
    big = [picture(r, page, 'nav_drawer', (W - pw - 28, 0, pw + 28, H), z + 100, pic, o['t_filters'], hidden=True),
           button(r, page, 'nav_drawer_close', (W - 60, 16, 44, 44), z + 101, '', link('Bookmark', cl, o['t_close']), ink, alt=o['t_close'], hidden=True)]
    for i, (t, c, label) in enumerate(fields):
        big.append(r.add_visual(page, f'nav_f{i + 1}', 'slicer', (W - pw + 18 + i // rows * 276, 100 + i % rows * 78, 258, 42), z + 110 + i,
            {'data': [{'properties': {'mode': Q('Dropdown')}}], 'header': [{'properties': {'show': L('false')}}], 'items': [{'properties': {'fontColor': C(ink), 'background': C(card), 'textSize': D(11)}}], **o.get('defaults', {}).get((t, c), {})},
            {'general': [{'properties': {'altText': Q(label)}}]}, True,
            {'queryState': {'Values': {'projections': [{'field': {'Column': {'Expression': {'SourceRef': {'Entity': t}}, 'Property': c}}, 'queryRef': f'{t}.{c}', 'nativeQueryRef': c, 'active': True}]}}},
            {'syncGroup': {'groupName': f'nav_{t}_{c}', 'fieldChanges': True, 'filterChanges': True}}))
    big.append(button(r, page, 'nav_clear', (W - pw + 24, H - 64, pw - 48, 40), z + 190, o['t_clear'], link('ClearAllSlicers', tip=o['t_clear']), ink, o['line'], o['hover'], hidden=True))
    r.add_bookmark(op, f'{o["t_filters"]}: {r.pages[page]["displayName"]}', page, big, []); r.add_bookmark(cl, f'{o["t_close"]}: {r.pages[page]["displayName"]}', page, [], big)

def make_room(r, page, left, top, foot=0):
    """Grows the canvas and moves the visuals, so nothing is squeezed. The shape stays close to 16:9."""
    d = r.pages[page]; W, H = d['width'], d['height']; w, h = W + left, H + top + foot; ratio = W / H; dx = left
    if not 1.5 <= w / h <= 1.8:
        if w / h > ratio: ratio = max(ratio, 16 / 9); top += 0 if foot else w / ratio - h; h = w / ratio
        else: dx += (h * ratio - w) / 2; w = h * ratio
    dx, top = round(dx), round(top)
    for f, v in r.visuals(page).items():
        if not v['name'].startswith('nav_') and 'parentGroupName' not in v:
            v['position']['x'] += dx; v['position']['y'] += top; r.save(f, v)
    d['width'], d['height'] = round(w), round(h)
    return dx, top
def page_name(r, page, x, y, h, o):
    r.add_visual(page, 'nav_title', 'textbox', (x, y, 520, h), 20050, {'general': [{'properties': {'paragraphs': [{'textRuns': [{'value': r.pages[page]['displayName'], 'textStyle': {'fontFamily': 'Segoe UI Semibold', 'fontSize': '16pt', 'color': o['ink']}}]}]}}]})

def options(r, a):
    th = r.theme(); hexes = lambda k, d: th[k] if re.fullmatch(r'#[0-9A-Fa-f]{6}', str(th.get(k, ''))) else d
    ink, card = hexes('foreground', '#1B1F27'), hexes('background', '#FFFFFF'); accent = a.accent or next((c for c in th.get('dataColors', []) if re.fullmatch(r'#[0-9A-Fa-f]{6}', c)), '#2563EB')
    bar = a.bar or (ink if luminance(ink) < .08 else card if luminance(card) < .08 else '#111827'); fg = '#FFFFFF'
    on = '#FFFFFF' if contrast(accent, '#FFFFFF') >= contrast(accent, '#111827') else '#111827'
    es = a.lang == 'es'; names = {r.pages[p]['displayName'].strip().lower(): p for p in r.visible()}; groups = []
    for part in filter(None, (x.strip() for x in (a.groups or '').split(';'))):
        g, _, ps = part.partition(':'); found = [(q.strip(), names.get(q.strip().lower())) for q in ps.split(',') if q.strip()]
        if miss := [q for q, k in found if not k]: sys.exit('no page called: ' + ', '.join(miss))
        groups.append((g.strip(), [k for _, k in found]))
    want = dict(x.split('=') for x in (a.icons or '').split(',') if '=' in x)
    items = [(p, r.pages[p]['displayName'], want.get(r.pages[p]['displayName']) or pick_icon(r.pages[p]['displayName'])) for p in r.visible()]
    return {'items': items, 'groups': groups, 'title': a.title or r.root.name.replace('.Report', ''), 'sub': a.subtitle or '', 'bar': bar, 'fg': fg, 'active': accent, 'on': on, 'art': '', 'card': card, 'ink': ink, 'mut': hexes('foregroundNeutralSecondary', ink), 'line': hexes('backgroundLight', '#E9E9E9'), 'hover': hexes('backgroundNeutral', '#DADADA'),
            't_open': 'Abrir menú' if es else 'Open menu', 't_close': 'Cerrar' if es else 'Close', 't_filters': 'Filtros' if es else 'Filters', 't_clear': 'Borrar filtros' if es else 'Clear filters'}
def remove(r):
    f = r.root / 'nav_state.json'; st = r.read(f) if f.exists() else {}; had, old, on_bar, lost = bool(st), {}, [], []
    for p, d in r.pages.items():      # a menu that came inside a template: nobody wrote down where things were, so its bar says how much room it took
        V = [v for v in r.visuals(p).values() if v['name'].startswith('nav_')]; had = had or bool(V); lost += [x['queryRef'] for v in V for s in v.get('visual', {}).get('query', {}).get('queryState', {}).values() for x in s['projections'] if 'licer' in v['visual']['visualType'] and x['queryRef'] not in lost]; b = next((v['position'] for v in V if v['name'] == 'nav_bar'), None)
        if p in st or not b: continue
        if b['x'] < 40 and b['width'] < d['width'] * .35 and b['height'] > d['height'] * .8: old[p] = 'x', 'width', round(b['x'] + b['width'])
        elif b['y'] < 40 and b['height'] < d['height'] * .2 and b['width'] > d['width'] * .8: old[p] = 'y', 'height', round(b['y'] + b['height'])
    for v in r.d.glob('pages/*/visuals/nav_*'): shutil.rmtree(v)
    for b in r.d.glob('bookmarks/nav_*.bookmark.json'): b.unlink()
    idx = r.d / 'bookmarks/bookmarks.json'
    if idx.exists():
        o = r.read(idx); o['items'] = [i for i in o['items'] if not i['name'].startswith('nav_')]
        r.save(idx, o) if o['items'] else shutil.rmtree(r.d / 'bookmarks')
    for pk in r.report.get('resourcePackages', []):
        for i in [i for i in pk['items'] if i['name'].startswith('nav_')]:
            pk['items'].remove(i); (r.root / 'StaticResources' / pk['name'] / i['path']).unlink(missing_ok=True)
    for p, (w, h, dx, dy, *more) in st.items():
        if p in r.pages:
            r.pages[p]['width'], r.pages[p]['height'] = w, h
            for g, v in r.visuals(p).items():
                if 'parentGroupName' in v: continue
                q = v['position']; new = q['x'] - dx, q['y'] - dy; was = (more[0] if more else {}).get(v['name'], new); q['x'], q['y'] = (b if abs(a - b) < .001 else a for a, b in zip(new, was)); r.save(g, v)
    for p, (at, size, n) in old.items():
        r.pages[p][size] -= n
        for g, v in r.visuals(p).items():
            if 'parentGroupName' in v: continue
            q = v['position']
            if q[at] + q[size] <= n + 2: v['isHidden'] = True; on_bar.append(f'{v["name"]} ({r.pages[p]["displayName"]})')
            else: over = max(0, n - q[at]); q[at] += over - n; q[size] -= over
            r.save(g, v)
    if on_bar: print('hidden, because they were on the old bar: ' + ', '.join(on_bar) + '. Give them another place, or delete them.')
    if lost: print('the old menu had these filters: ' + ', '.join(lost) + '. To keep them, use --filters.')
    f.unlink(missing_ok=True); r.finish(); return had
def fields_of(r):
    """Checks slicer fields against the model next to the report, when there is one."""
    ref = r.root / 'definition.pbir'; got = set()
    if ref.exists():
        p = r.read(ref).get('datasetReference', {}).get('byPath', {}).get('path')
        for f in (r.root / p).resolve().glob('definition/tables/*.tmdl') if p else []:
            t = None
            for line in f.read_text(encoding='utf-8-sig').splitlines():
                if m := re.match(r"table (?:'([^']+)'|(\S+))", line): t = m[1] or m[2]
                elif m := re.match(r"\tcolumn (?:'([^']+)'|([^\s=]+))", line): got.add((t, m[1] or m[2]))
    return got
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['inspect', 'apply', 'remove']); ap.add_argument('report')
    ap.add_argument('--style', choices=STYLES, default='sidebar'); ap.add_argument('--title'); ap.add_argument('--subtitle'); ap.add_argument('--lang', choices=['en', 'es'], default='en')
    ap.add_argument('--accent', help='#RRGGBB, default: first theme colour'); ap.add_argument('--bar', help='#RRGGBB for the bar'); ap.add_argument('--icons', help='"Page name=icon,..." from: ' + ', '.join(ICONS)); ap.add_argument('--groups', help='"Sales: Overview, Products; Finance: Profit and loss" puts pages under small headings'); ap.add_argument('--filters', help='"Table.Column,Table.Column" adds a filter panel')
    a = ap.parse_args(); r = Report(a.report); o = options(r, a)
    if a.command == 'inspect':
        for p, label, ic in o['items']:
            v = [x for x in r.visuals(p).values()]; own = [x for x in v if not x['name'].startswith('nav_')]
            print(f'{label}: {r.pages[p]["width"]:g} x {r.pages[p]["height"]:g}, {len(own)} visuals, {"has nav_ menu" if len(v) > len(own) else "no menu"}, icon {ic}')
        print('accent', o['active'], 'bar', o['bar'], 'text on accent', o['on']); print('fields:', ', '.join(sorted(f'{t}.{c}' for t, c in fields_of(r))) or 'model not found next to the report'); return
    if a.command == 'remove': print('menu removed, page sizes restored' if remove(r) else 'no menu to remove'); return
    fs = [tuple(x.strip().split('.', 1)) for x in (a.filters or '').split(',') if '.' in x]; known = fields_of(r)
    if bad := [f'{t}.{c}' for t, c in fs if known and (t, c) not in known]: sys.exit('not in the model: ' + ', '.join(bad) + '. Run inspect to list the fields.')
    if contrast(o['bar'], o['fg']) < 4.5 or contrast(o['active'], o['on']) < 4.5: sys.exit(f'text contrast is under 4.5:1 (bar {contrast(o["bar"], o["fg"]):.1f}, active item {contrast(o["active"], o["on"]):.1f}). Choose another --bar or --accent.')
    for p in r.visible() if fs else []:   # before touching anything: a report never loses the menu it had
        W, H = r.pages[p]['width'], r.pages[p]['height']; most = max(1, int((H - 176) // 78)) * int((W * .6 - 24) // 276)
        if len(fs) > most: sys.exit(f'{len(fs)} filters do not fit on "{r.pages[p]["displayName"]}". Use {most} or fewer.')
    if a.style not in ('tabs', 'dock') and spots(o, GAP + 84)[2] > min(r.pages[p]['height'] for p in r.visible()) - GAP: sys.exit('too many pages for this menu: the list is taller than the page. Use fewer pages or --style tabs.')
    if remove(r): r = Report(a.report)
    state = {}
    for p in r.visible():
        w, h = r.pages[p]['width'], r.pages[p]['height']; before = {v['name']: dict(v['position']) for v in r.visuals(p).values()}
        left, top = {'sidebar': (236, 0), 'tree': (236, 0), 'rail': (70, 0), 'tabs': (0, 64), 'dock': (0, 0)}[a.style]
        dx, head = make_room(r, p, left, top + (56 if fs else 0), 76 if a.style == 'dock' else 0); free = head - top   # free: empty band above the content
        add_menu(r, p, a.style, o)
        if free >= 48: page_name(r, p, dx + 24, top + (free - 40) // 2 + 4, 40, o)
        if fs: add_drawer(r, p, o, [(t, c, c) for t, c in fs], (r.pages[p]['width'] - 140, top + (free - 40) // 2 + 4, 116, 40))
        state[p] = [w, h, dx, head, {n: [q['x'], q['y']] for n, q in before.items() if q['x'] + dx - dx != q['x'] or q['y'] + head - head != q['y']}]      # the last one: positions with decimals, to give them back to the last digit
    r.save(r.root / 'nav_state.json', state); r.finish()
    print(f'{a.style} menu added to {len(state)} pages' + (f', filter panel with {len(fs)} fields' if fs else '') + '. Reload the report in Power BI Desktop. In edit view, use Ctrl+click on the buttons.')
if __name__ == '__main__': main()
