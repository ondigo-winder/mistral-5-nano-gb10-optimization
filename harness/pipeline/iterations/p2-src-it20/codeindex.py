"""Deterministic structural index for source code. Source text is parsed, never executed.

Python files are parsed with ast (definitions, qualified names, imports, call sites).
C files use a conservative brace/regex scan; anything that does not parse falls back to
plain lexical identifiers. Paths and 1-based line numbers are always the original ones.
"""
import ast, re
from dataclasses import dataclass, field

IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
CHAIN = re.compile(r'[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+')
C_KEYWORDS = set('if for while switch return sizeof else do case goto typedef struct union enum'.split())


@dataclass(frozen=True)
class Symbol:
    path: str
    qual: str        # e.g. ThreadPoolExecutor.submit
    name: str        # e.g. submit
    kind: str        # def, class, cfunc, macro
    start: int       # first line (decorators included), 1-based
    end: int         # last line inclusive


@dataclass
class FileIndex:
    path: str
    mode: str                                   # python, c, lexical
    symbols: list = field(default_factory=list)  # ordered by (start, -end)
    defs: dict = field(default_factory=dict)     # name -> [Symbol]
    calls: dict = field(default_factory=dict)    # name -> [line]
    imports: list = field(default_factory=list)  # (line, module, name)
    idents: dict = field(default_factory=dict)   # line -> frozenset of exact identifiers

    def innermost(self, line):
        best = None
        for s in self.symbols:
            if s.start <= line <= s.end and (best is None or s.end - s.start < best.end - best.start):
                best = s
        return best


def _line_idents(lines):
    return {i: frozenset(IDENT.findall(s)) for i, s in enumerate(lines, 1)}


def index_python(path, body):
    lines = body.splitlines()
    fi = FileIndex(path, 'python', idents=_line_idents(lines))
    try:
        tree = ast.parse(body, filename=path)
    except (SyntaxError, ValueError):
        fi.mode = 'lexical'
        return fi

    def visit(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                qual = prefix + child.name
                kind = 'class' if isinstance(child, ast.ClassDef) else 'def'
                sym = Symbol(path, qual, child.name, kind, start, child.end_lineno or child.lineno)
                fi.symbols.append(sym)
                fi.defs.setdefault(child.name, []).append(sym)
                visit(child, qual + '.')
            else:
                if isinstance(child, ast.Call):
                    f = child.func
                    name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
                    if name:
                        fi.calls.setdefault(name, []).append(child.lineno)
                elif isinstance(child, ast.Import):
                    for a in child.names:
                        fi.imports.append((child.lineno, a.name, a.asname or a.name))
                elif isinstance(child, ast.ImportFrom):
                    for a in child.names:
                        fi.imports.append((child.lineno, child.module or '', a.asname or a.name))
                visit(child, prefix)
    visit(tree, '')
    fi.symbols.sort(key=lambda s: (s.start, -s.end, s.qual))
    for v in fi.calls.values():
        v.sort()
    return fi


def _strip_c(line, state):
    """Remove comments and string literals from one C line. state carries an open block comment."""
    out = []
    i = 0
    in_block = state[0]
    while i < len(line):
        if in_block:
            j = line.find('*/', i)
            if j < 0:
                i = len(line)
                break
            in_block = False
            i = j + 2
            continue
        c = line[i]
        if line.startswith('/*', i):
            in_block = True
            i += 2
        elif line.startswith('//', i):
            break
        elif c in '"\'':
            j = i + 1
            while j < len(line) and line[j] != c:
                j += 2 if line[j] == '\\' else 1
            i = j + 1
        else:
            out.append(c)
            i += 1
    state[0] = in_block
    return ''.join(out)


def index_c(path, body):
    lines = body.splitlines()
    fi = FileIndex(path, 'c', idents=_line_idents(lines))
    state = [False]
    clean = [_strip_c(s, state) for s in lines]
    head = re.compile(r'^(?:[A-Za-z_][\w\s\*]*?[\s\*])?([A-Za-z_]\w*)\s*\(')
    i = 0
    try:
        while i < len(clean):
            s = clean[i]
            m = re.match(r'#\s*define\s+([A-Za-z_]\w*)', s)
            if m:
                end = i
                while end + 1 < len(lines) and lines[end].rstrip().endswith('\\'):
                    end += 1
                sym = Symbol(path, m[1], m[1], 'macro', i + 1, end + 1)
                fi.symbols.append(sym)
                fi.defs.setdefault(m[1], []).append(sym)
                i = end + 1
                continue
            m = head.match(s)
            if m and m[1] not in C_KEYWORDS and not s.rstrip().endswith(';'):
                # The signature may span lines; the body must open with a brace before a ';'.
                j = i
                sig = s
                while '{' not in clean[j] and ';' not in clean[j] and j - i < 8 and j + 1 < len(clean):
                    j += 1
                    sig += clean[j]
                if '{' in clean[j] and ';' not in sig.split('{')[0]:
                    depth = 0
                    k = j
                    opened = False
                    while k < len(clean):
                        depth += clean[k].count('{') - clean[k].count('}')
                        opened = opened or '{' in clean[k]
                        if opened and depth <= 0:
                            break
                        k += 1
                    if k >= len(clean) or depth != 0:
                        raise ValueError('unbalanced')
                    start = i
                    # Return type on the previous line (K&R / CPython style).
                    if i > 0 and re.fullmatch(r'\s*(?:static\s+)?(?:inline\s+)?[A-Za-z_][\w\s\*]*', clean[i - 1] or '-') \
                            and clean[i - 1].strip() and not clean[i - 1].rstrip().endswith((';', '}', '{', ')')):
                        start = i - 1
                    sym = Symbol(path, m[1], m[1], 'cfunc', start + 1, k + 1)
                    fi.symbols.append(sym)
                    fi.defs.setdefault(m[1], []).append(sym)
                    i = k + 1
                    continue
            i += 1
    except ValueError:
        fi.symbols = []
        fi.defs = {}
        fi.mode = 'lexical'
        return fi
    for n, s in enumerate(clean, 1):
        for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', s):
            if m[1] not in C_KEYWORDS:
                fi.calls.setdefault(m[1], []).append(n)
    fi.symbols.sort(key=lambda s: (s.start, -s.end, s.qual))
    return fi


def index_file(path, kind, body):
    if kind != 'code':
        return None
    if path.endswith('.py'):
        return index_python(path, body)
    if path.endswith(('.c', '.h')):
        return index_c(path, body)
    lines = body.splitlines()
    return FileIndex(path, 'lexical', idents=_line_idents(lines))


def query_identifiers(q, known=()):
    """Exact code identifiers mentioned in a query: snake_case, CamelCase, dotted chains,
    names followed by (), and words that are defined symbols in the corpus. Order-preserving."""
    out = []
    for chain in CHAIN.findall(q):
        for part in [chain] + chain.split('.'):
            if part not in out:
                out.append(part)
    for w in IDENT.findall(q):
        codey = ('_' in w.strip('_') or w.startswith('_') or re.search(r'[a-z][A-Z]|[A-Z]{2,}[a-z]', w)
                 or re.search(r'\b' + re.escape(w) + r'\(', q))
        if (codey or w in known) and w not in out:
            out.append(w)
    return out


class CodeIndex:
    def __init__(self, sources):
        self.files = {}
        self.defs = {}
        for path, kind, body in sources:
            fi = index_file(path, kind, body)
            if fi is None:
                continue
            self.files[path] = fi
            for name, syms in fi.defs.items():
                self.defs.setdefault(name, []).extend(syms)

    def known(self):
        return self.defs

    def definitions(self, name, exclude=None):
        """Definitions of name across files, deterministic order (path, line)."""
        return sorted((s for s in self.defs.get(name, ()) if s.path != exclude), key=lambda s: (s.path, s.start))
