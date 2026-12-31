"""Reads DAX word by word, without comments, and says what an expression gives: words, a whole number or a number with decimals.
It is used to know if a measure needs a number format, and if a picture made with DAX breaks for the people who write decimals with a comma."""
import re

LEX = re.compile(r"""//[^\n]*|--[^\n]*|/\*[\s\S]*?(?:\*/|$)|"(?:[^"]|"")*(?:"|$)|'(?:[^']|'')*(?:'|$)|\[(?:[^\]]|\]\])*(?:\]|$)|[^\W\d][\w.]*|\d[\d.]*(?:[eE][+-]?\d+)?|\s+|[\s\S]""")
WORD = re.compile(r'[^\W\d]')
low = lambda s: str(s if s is not None else '').lower()
lex = lambda x: [t for t in LEX.findall(str(x or '')) if not (t.isspace() or t.startswith(('//', '--', '/*')))]
column = lambda t: t[1:-1].replace(']]', ']')      # [Name]
quoted = lambda t: t[1:-1].replace("''", "'")      # 'Name'

KIND = {f: k for k, s in {
    'text': 'concatenate substitute left right mid upper lower rept unichar trim fixed replace combinevalues userculture username userprincipalname',
    'whole': 'int count counta countx countax countblank countrows distinctcount distinctcountnoblank rank rankx rownumber year month day weekday weeknum quarter hour minute second len search find datediff quotient sign isblank hasonevalue hasonefilter isfiltered isinscope containsstring unicode code randbetween true false',
    'decimal': 'divide sqrt exp ln log log10 sin cos tan asin acos atan pi rand radians degrees average averagea averagex median medianx percentile.inc percentile.exc percentilex.inc percentilex.exc stdev.p stdev.s stdevx.p stdevx.s var.p var.s varx.p varx.s'}.items() for f in s.split()}
FIRST = {'calculate', 'abs', 'sum', 'maxa', 'mina', 'selectedvalue', 'values', 'lookupvalue', 'firstnonblankvalue', 'lastnonblankvalue'}
RANK = {'||': 1, '&&': 2, '=': 3, '<': 3, '>': 3, 'in': 3, '&': 4, '+': 5, '-': 5, '*': 6, '/': 6, '^': 7}
PATH = re.compile(r'[\sMLHVCSQTAZ\d.,()-]+', re.I)


def either(kinds):
    kinds = [k for k in kinds if k != 'blank']
    return 'decimal' if 'decimal' in kinds else kinds[0] if kinds and all(k == kinds[0] for k in kinds) else None


def sums(a, b): return 'decimal' if 'decimal' in (a, b) else 'whole' if a == b == 'whole' else None


class Reader:
    """Follows one formula. When a number with decimals falls inside a tag of a picture, its text goes to self.inside_tag."""
    def __init__(self, dax, model, home, memo): self.X = lex(dax); self.L = [low(t) for t in self.X]; self.M, self.home, self.memo = model, home, memo; self.env = {}; self.i = 0; self.inside = None; self.inside_tag = []

    def run(self): out = self.expr(0); return 'text' if out == 'local' else out
    def at(self, k): return self.X[k] if 0 <= k < len(self.X) else ''
    def word(self, k): return bool(WORD.match(self.at(k)))
    def said(self, a, b): return re.sub(r' ([),])', r'\1', ' '.join(self.X[a:b])).replace('( ', '(')[:46]

    def field(self, table, name):
        k = low(name)
        if table is None and f'[{k}]' in self.env: return self.env[f'[{k}]']
        c = self.M.column.get(low(self.home if table is None else table), {}).get(k); m = self.M.measure.get(k)
        if c and (table is not None or not m): return {'int64': 'whole', 'double': 'decimal', 'decimal': 'decimal', 'string': 'text'}.get(c.type)
        if not m: return None
        if id(m) not in self.memo: self.memo[id(m)] = None; self.memo[id(m)] = Reader(m.x, self.M, m.table.name, self.memo).run()
        return self.memo[id(m)]

    def op(self):
        x = self.at(self.i); two = x + self.at(self.i + 1)
        if two in ('&&', '||'): return two, RANK[two], 2
        if two in ('<=', '>=', '<>', '=='): return '=', 3, 2
        w = low(x); return (w, RANK[w], 1) if w in RANK else None

    def call(self):
        f, was, A = self.L[self.i], self.inside, []; self.i += 2
        while self.i < len(self.X) and self.X[self.i] != ')':
            a = self.i; self.inside = False if f in ('substitute', 'format') else was; kind = self.expr(0); last = A[-1] if A else None; A.append((kind, a, self.i))
            if last and last[2] - last[1] == 1 and self.X[last[1]][0] == '"': self.env[f'[{low(self.X[last[1]][1:-1])}]'] = kind
            if self.at(self.i) != ')': self.i += 1
        self.i += 1; self.inside = was; K = lambda j: A[j][0] if j < len(A) else None; one = lambda j: self.X[A[j][1]] if j < len(A) and A[j][2] - A[j][1] == 1 else ''
        if f == 'format': return 'local' if len(A) < 3 and re.search(r'\.[0#]', one(1)) else 'text'      # without a language it writes the comma of each reader
        if f in ('round', 'roundup', 'rounddown', 'trunc'):
            n = ''.join(self.X[A[1][1]:A[1][2]]) if len(A) > 1 else '0'
            return 'whole' if K(0) == 'whole' else ('decimal' if int(n) > 0 else 'whole') if re.fullmatch(r'-?\d+', n) else None
        if f == 'if': return either([K(1), K(2) if len(A) > 2 else 'blank'])
        if f in ('iferror', 'coalesce'): return either([a[0] for a in A])
        if f == 'switch': return either([a[0] for j, a in enumerate(A) if j > 1 and (j % 2 == 0 or j == len(A) - 1)])
        if f in ('max', 'min'): return either([K(0), K(1)]) if len(A) > 1 else K(0)
        if f in FIRST: return K(0)
        if f in ('sumx', 'maxx', 'minx', 'ceiling', 'floor', 'mround'): return K(1)
        if f in ('mod', 'power'): return sums(K(0), K(1))
        if f == 'concatenatex':
            if K(1) == 'decimal' and was: self.inside_tag.append(self.said(A[1][1], A[1][2]))
            return 'text'
        return 'blank' if f == 'blank' else KIND.get(f)

    def first(self):
        x = self.at(self.i)
        if not x: return None
        if self.L[self.i] == 'var' and self.word(self.i + 1):
            was = self.inside
            while self.i < len(self.X) and self.L[self.i] == 'var':
                n, at = low(self.at(self.i + 1)), self.i; self.i += 3; self.inside = None; self.env[n] = self.expr(0)
                if self.i <= at: break
            if low(self.at(self.i)) == 'return': self.i += 1
            self.inside = was; return self.expr(0)
        if self.L[self.i] == 'not': self.i += 1; self.expr(3); return 'whole'
        if x in '-+': self.i += 1; return self.expr(6)
        if x == '{': return self.table()
        if x == '(':
            end = ')'; got = []; self.i += 1
            while self.i < len(self.X) and self.X[self.i] != end:
                a = self.i; got.append(self.expr(0))
                if self.at(self.i) == ',' or self.i == a or self.at(self.i) != end: self.i += 1
            self.i += 1; return got[0] if got else None
        if x[0] == '"': self.i += 1; return 'text'
        if x[0] in '0123456789':
            self.i += 1
            try: return 'whole' if float(x) % 1 == 0 else 'decimal'
            except ValueError: return 'whole'
        if x[0] == '[': self.i += 1; return self.field(None, column(x))
        if x[0] == "'":
            self.i += 1
            if self.at(self.i)[:1] != '[': return None
            self.i += 1; return self.field(quoted(x), column(self.X[self.i - 1]))
        if self.word(self.i):
            if self.at(self.i + 1) == '(': return self.call()
            if self.at(self.i + 1)[:1] == '[': self.i += 2; return self.field(x, column(self.X[self.i - 1]))
            self.i += 1; return self.env.get(low(x))
        self.i += 1; return None

    def table(self):
        """A table written by hand, { (1, 2.5), (2, 5) }. Its columns are called [Value1], [Value2], or [Value] if there is only one."""
        rows = []; self.i += 1
        while self.i < len(self.X) and self.X[self.i] != '}':
            at, row = self.i, []
            if self.X[at] == '(':
                self.i += 1
                while self.i < len(self.X) and self.X[self.i] != ')':
                    a = self.i; row.append(self.expr(0))
                    if self.at(self.i) == ',' or self.i == a or self.at(self.i) != ')': self.i += 1
                self.i += 1
                if self.at(self.i) not in (',', '}', ''): self.i, row = at, []      # it was the start of a sum, not a row
            if not row: row = [self.expr(0)]
            rows.append(row)
            if self.at(self.i) != '}' or self.i == at: self.i += 1
        self.i += 1; wide = max(map(len, rows), default=0)
        for k in range(wide): self.env['[value]' if wide == 1 else f'[value{k + 1}]'] = either([r[k] for r in rows if k < len(r)])
        return rows[0][0] if rows else None

    def expr(self, least):
        start, was = self.i, self.inside; left = self.first()
        while True:
            o = self.op()
            if not o or o[1] <= least: return left
            if o[0] != '&': self.i += o[2]; right = self.expr(o[1]); left = 'whole' if o[1] < 4 else 'decimal' if o[0] == '/' else sums(left, right); continue
            words = before = None; self.inside = was      # a chain of pieces: it matters if each one falls inside a tag
            def judge(a, b, k):
                nonlocal words, before
                if b - a == 1 and self.X[a][0] == '"':
                    words = self.X[a][1:-1]; lt, gt = words.rfind('<'), words.rfind('>')
                    if lt != gt: self.inside = lt > gt
                    return
                path = words is not None and k == 'decimal' and (words.endswith("='") or PATH.fullmatch(words) and (re.search(r'[MLHVCSQTA]\s*$', words, re.I) or before in ('decimal', 'whole')))
                if k in ('decimal', 'local') and self.inside or self.inside is None and path: self.inside_tag.append(self.said(a, b))
                before, words = k, None
            judge(start, self.i, left)
            while self.at(self.i) == '&' and self.at(self.i + 1) != '&':
                self.i += 1; a = self.i; k = self.expr(4); judge(a, self.i, k)
                if self.i == a: self.i += 1
            self.inside = was; left = 'text'
