"""Conservative duplicate detection for verified report rows.

A row is only treated as a near-duplicate when it adds nothing that could carry meaning:
no new number, identifier, quoted string, negation, condition or modality. Rows that differ
in any such token are always kept. Exact duplicates (ignoring case, punctuation and
citation markers) are dropped.
"""
import re

STOP = set('''a an and are as at be been by can for from has have in into is it its of on or that the their
this these those to was were which with will would also then than so such there they them both each other
any all one two whereas while'''.split())
NEG = {'not', 'no', 'never', 'none', 'nor', 'cannot', 'without', 'neither', "n't", 'false', 'fails', 'fail'}
COND = {'if', 'unless', 'when', 'whenever', 'except', 'only', 'until', 'provided', 'before', 'after',
        'otherwise', 'instead', 'unlike', 'once', 'while', 'where'}
MODAL = {'must', 'shall', 'should', 'may', 'might', 'required', 'recommended', 'optional', 'mandatory'}
NUMWORDS = set('''zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand
million first second third half percent'''.split())
CITE = re.compile(r'\s*\[S\d+\]')


def plain(s):
    return CITE.sub('', s)


def words(s):
    return re.findall(r"[a-z0-9_]+(?:'[a-z]+)?", plain(s).casefold().replace("n't", " n't"))


def content(s):
    return [w for w in words(s) if w not in STOP]


def protected(s):
    """Tokens whose presence changes meaning. Returned as a sorted tuple for determinism."""
    t = plain(s)
    out = set()
    out.update(re.findall(r'\d+(?:[.,]\d+)*%?', t))
    out.update(m for m in re.findall(r'[A-Za-z_][\w]*(?:\.[A-Za-z_]\w*)+|\w+\(\)?|[A-Za-z]*_[\w]*|[a-z]+[A-Z]\w*|`[^`]+`', t))
    out.update('"' + q for q in re.findall(r'"([^"]{1,80})"', t))
    low = set(words(t)) | ({"n't"} if "n't" in t.casefold() else set())
    out.update(low & (NEG | COND | MODAL | NUMWORDS))
    return tuple(sorted(out))


def polarity(s):
    w = set(words(s))
    return bool(w & NEG) or "n't" in plain(s).casefold()


def normal(s):
    return ' '.join(words(s))


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


def relation(new, old, near=0.6, contain=0.85):
    """exact, near or distinct. near requires high content overlap AND no new protected token
    AND the same polarity; otherwise the row is distinct."""
    if normal(new) == normal(old):
        return 'exact'
    cn, co = content(new), content(old)
    if not cn:
        return 'distinct'
    overlap = jaccard(cn, co)
    covered = len(set(cn) & set(co)) / len(set(cn))
    if overlap < near and covered < contain:
        return 'distinct'
    if not set(protected(new)) <= set(protected(old)):
        return 'distinct'
    if polarity(new) != polarity(old):
        return 'distinct'
    return 'near'


def duplicate_of(new, others):
    """First earlier row that makes new redundant, with the relation; else (None, 'distinct')."""
    for i, o in enumerate(others):
        r = relation(new, o)
        if r != 'distinct':
            return i, r
    return None, 'distinct'


# ---- Measurement (fixed criterion, independent of the decision thresholds above) ----
def shingles(s, n=4):
    w = content(s)
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def repetition(rows):
    """Share of rows (after the first) that repeat an earlier row: content Jaccard >= 0.5
    or >= 50% of their content 4-grams already seen in one earlier row."""
    rows = [r for r in rows if r.strip()]
    rep = 0
    for i, r in enumerate(rows):
        c, sh = content(r), shingles(r)
        for o in rows[:i]:
            if jaccard(c, content(o)) >= 0.5 or (sh and len(sh & shingles(o)) / len(sh) >= 0.5):
                rep += 1
                break
    return dict(rows=len(rows), repeated=rep, rate=rep / len(rows) if rows else 0.0)
