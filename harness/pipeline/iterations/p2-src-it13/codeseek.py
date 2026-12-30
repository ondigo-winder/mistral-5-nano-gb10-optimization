"""Code-aware variant of the path-scoped Finder. No access to test labels or gold answers.

For code files the lexical line score is extended with structural signals from codeindex:
definition lines of identifiers named in the query, exact identifier call sites, and
qualified names. Passages are aligned to function/class boundaries when they fit the same
1350-character budget, so a cited span keeps its signature. Non-code files keep the
original behaviour exactly.
"""
import re, math
from collections import Counter
from retrieval import terms, Passage
from seek import Finder
from codeindex import CodeIndex, query_identifiers

LIMIT = 1350
W_DEF, W_WORD, W_QUAL, W_REF, W_CALL = 14.0, 3.0, 12.0, 4.0, 2.0


class CodeFinder(Finder):
    def __init__(self, index, sources=None):
        super().__init__(index)
        if sources is None:
            # Rebuild file bodies from overlapping corpus parts (original line numbers kept).
            sources = []
            for path, lines in self.files.items():
                n = max(lines) if lines else 0
                body = '\n'.join(lines.get(i, '') for i in range(1, n + 1))
                sources.append((path, self.meta[path][0], body))
        self.code = CodeIndex(sources)
        self.stats = Counter()

    def _size(self, lines, a, b):
        return sum(len(lines[u]) + 1 for u in range(a, b + 1))

    def _window(self, path, i, lead):
        """Contiguous span around line i, preferring the enclosing symbol's boundaries."""
        lines = self.files[path]
        fi = self.code.files.get(path)
        sym = fi.innermost(i) if fi else None
        if sym:
            a, b = max(sym.start, min(lines)), min(sym.end, max(lines))
            if self._size(lines, a, b) <= LIMIT and b - a < 40:
                self.stats['whole_symbol'] += 1
                return a, b
            # Keep the signature when the hit is close to it.
            if self._size(lines, a, i) <= LIMIT * 0.85:
                b = i
                while b + 1 <= sym.end and b + 1 in lines and self._size(lines, a, b + 1) <= LIMIT:
                    b += 1
                self.stats['signature_window'] += 1
                return a, b
        # Fallback: the original centred growth.
        a = b = i
        for step in range(1, 24):
            j = i - step if step <= lead else b + 1
            if j not in lines:
                continue
            if self._size(lines, min(a, j), max(b, j)) > LIMIT:
                if j > b:
                    break
                continue
            a, b = min(a, j), max(b, j)
        self.stats['lexical_window'] += 1
        return a, b

    def align(self, h):
        """Start a text passage at its paragraph/heading boundary when that is at most 6 lines earlier,
        trimming the end so the 1350-character budget holds and the original centre line stays in."""
        lines = self.files[h.path]
        a, b = h.start, h.start + len(h.lines) - 1
        lead = 8 if h.kind == 'tech' else 5
        for s in range(a, max(min(lines), a - 6) - 1, -1):
            if s == a and (a - 1 not in lines or not lines[a - 1].strip()):
                return h
            if s < a and (s - 1 not in lines or not lines[s - 1].strip()) and lines.get(s, '').strip():
                nb = b
                while nb > s and self._size(lines, s, nb) > LIMIT:
                    nb -= 1
                if nb < min(b, a + lead):
                    return h
                self.stats['aligned'] += 1
                return Passage(h.path, h.kind, s, tuple(lines[j] for j in range(s, nb + 1)), h.digest)
        return h

    HEADING = re.compile(r'^\s{0,3}\d+(?:\.\d+)*\.?\s+[A-Z]')

    def heading_align(self, h):
        """Technical text only: start the first-choice passage at its numbered section heading when that heading is
        at most 12 lines earlier, dropping at most two trailing lines so the 1350-character budget holds."""
        lines = self.files[h.path]
        a, b = h.start, h.start + len(h.lines) - 1
        for s in range(a - 1, max(min(lines), a - 12) - 1, -1):
            if self.HEADING.match(lines.get(s, '')) and (s - 1 not in lines or not lines[s - 1].strip()):
                nb = b
                while nb > s and self._size(lines, s, nb) > LIMIT:
                    nb -= 1
                if nb < b - 2:
                    return h
                self.stats['aligned_heading'] += 1
                return Passage(h.path, h.kind, s, tuple(lines[j] for j in range(s, nb + 1)), h.digest)
        return h

    def initial(self, queries, paths):
        out = []
        for h in super().initial(queries, paths):
            x = self.heading_align(h) if h.kind == 'tech' else h
            if x not in out:
                out.append(x)
        return out

    def search(self, path, q, k=3):
        fi = self.code.files.get(path)
        if fi is None or self.meta[path][0] != 'code':
            out = []
            for h in super().search(path, q, k):
                x = self.align(h)
                if x not in out:
                    out.append(x)
            return out
        lines = self.files[path]
        if path not in self.cache:
            words = {i: terms(s) for i, s in lines.items()}
            self.cache[path] = (words, Counter(t for bag in words.values() for t in bag))
        words, freq = self.cache[path]
        query = terms(q.replace(path, ''))
        weight = {t: math.log(1 + len(lines) / (1 + freq[t])) for t in sorted(query)}
        phrases = re.findall(r'\b\d+(?:\.\d+)+\b|[A-Za-z_]\w*_\w+', q)
        idents = query_identifiers(q, fi.defs)
        strong = set(query_identifiers(q))  # snake_case, CamelCase, dotted or called: unambiguous code names
        quals = [x for x in idents if '.' in x]
        defline = {}
        for name in idents:
            w = W_DEF if name in strong else W_WORD  # plain English words that happen to be symbol names
            for s in fi.defs.get(name, ()):
                defline[s.start] = defline.get(s.start, 0) + w
                # Signature line when decorators precede it.
                for j in range(s.start + 1, min(s.end, s.start + 6) + 1):
                    if re.match(r'\s*(?:async\s+)?(?:def|class)\s+' + re.escape(name) + r'\b', lines.get(j, '')):
                        defline[j] = defline.get(j, 0) + w
        for qn in quals:
            for s in fi.symbols:
                if s.qual == qn or s.qual.endswith('.' + qn):
                    defline[s.start] = defline.get(s.start, 0) + W_QUAL
        calls = {}
        for name in idents:
            if name not in strong:
                continue
            for j in fi.calls.get(name, ()):
                calls[j] = calls.get(j, 0) + W_CALL
        ranks = []
        for i, s in lines.items():
            exact = [x for x in idents if x in fi.idents.get(i, ()) or ('.' in x and x in s)]
            if not words[i] & query and not exact and i not in defline:
                continue
            bonus = 50 if s.strip().lower().startswith(q.lower()) else 0
            near = set.union(*(words.get(j, set()) for j in range(i - 2, i + 3)))
            score = sum(v * ((t in words[i]) + .45 * (t in near)) for t, v in weight.items())
            score += sum(9 for t in phrases if re.search(r'(?<![\w.])' + re.escape(t) + r'(?!\w)', s, re.I))
            score += W_REF * sum(x in strong for x in exact) + defline.get(i, 0) + calls.get(i, 0)
            if re.match(r'\s*(?:async )?(?:class|def) ', s):
                score *= 1.35
            ranks.append((-score - bonus, i))
        hits = []
        lead = 8 if self.meta[path][0] == 'tech' else 5
        kind, digest = self.meta[path]
        for _, i in sorted(ranks):
            if any(x.start <= i < x.start + len(x.lines) for x in hits):
                continue
            a, b = self._window(path, i, lead)
            p = Passage(path, kind, a, tuple(lines[j] for j in range(a, b + 1)), digest)
            if p in hits:
                continue
            hits.append(p)
            if len(hits) >= k:
                break
        return hits

    def cross(self, path, q, k=2):
        """Definitions of identifiers from the query that live in other files of the corpus."""
        fi = self.code.files.get(path)
        if fi is None:
            return []
        out = []
        for name in query_identifiers(q, self.code.known()):
            if name in fi.defs or len(name) < 4:
                continue
            for s in self.code.definitions(name, exclude=path)[:1]:
                a, b = self._window(s.path, s.start, 5)
                lines = self.files[s.path]
                kind, digest = self.meta[s.path]
                p = Passage(s.path, kind, a, tuple(lines[j] for j in range(a, b + 1)), digest)
                if p not in out:
                    out.append(p)
            if len(out) >= k:
                break
        self.stats['cross'] += len(out)
        return out
