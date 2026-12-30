"""SYNTHETIC unit tests for phase 2 (CPU only, fake model). These are not GB10 measurements."""
import json, os, sys, subprocess, textwrap, unittest, importlib, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from fakes import FakeModel, FakeSession, SRC
import topics, verify, dedup, codeindex, codeseek
from retrieval import Passage, Corpus


def P(lines, path='doc.txt', start=1, kind='tech'):
    return Passage(path, kind, start, tuple(lines), 'd' * 64)


class FakePipe:
    """Minimal pipeline stand-in for Verifier tests."""
    def __init__(self, model):
        self.model = model
        self.calls = []
        self.audit = []

    def call(self, prompt, limit, stage):
        if isinstance(prompt, tuple):
            prompt = prompt[0] + '\n' + prompt[1]
        r = self.model(['Q', prompt], limit, stage, True)
        self.calls.append(dict(stage=stage, prompt_hash=r['prompt_hash'], generated=r['generated'], n=r['n'], cached=r['cached'], seconds=0.01))
        return r['text'] if r['finish'] == 'stop' else ''


LINES = ['The parser rejects duplicate member names in strict mode.',
         'Object members are returned in insertion order by the generator.',
         'The maximum nesting depth is 512 levels by default.',
         'Encoders must not emit a byte order mark at the start.']


class TestRiskAndGate(unittest.TestCase):
    def test_risk_levels(self):
        self.assertEqual(verify.risk('Object members are returned in insertion order by the generator.')[0], 'low')
        for claim in ['The depth is 512 levels.', 'Encoders must not emit a mark.', 'If strict is set it fails.',
                      'The law of New York governs the agreement.', 'Proposed test: feed two names.']:
            self.assertEqual(verify.risk(claim)[0], 'high', claim)

    def test_gate_numbers_and_words(self):
        self.assertEqual(verify.gate('The depth is 512 levels.', LINES), [])
        self.assertEqual(verify.gate('The depth is 256 levels.', LINES), ['256'])
        self.assertEqual(verify.gate('It lasts 20 years.', ['shall expire twenty (20) years after']), [])
        self.assertEqual(verify.gate('It lasts 12 months.', ['for twelve months after notice']), [])

    def test_gate_identifiers(self):
        lines = ['def _cull(self):', '    self._cache.popitem(last=False)']
        self.assertEqual(verify.gate('_cull() calls popitem on the cache.', lines), [])
        self.assertEqual(verify.gate('_cull() calls move_to_end on the cache.', lines), ['move_to_end'])
        # Qualified name: only the final component must be literal.
        self.assertEqual(verify.gate('LocMemCache._cull evicts entries.', lines), [])
        # Proposed tests may introduce new test values.
        self.assertEqual(verify.gate('Proposed test: set cull_frequency to 7 and check popitem.', lines), [])


class TestMeta(unittest.TestCase):
    def test_meta_statements(self):
        self.assertTrue(verify.meta('No renewal terms are detailed in this excerpt.'))
        self.assertTrue(verify.meta('It does not mention any notice requirements.'))
        self.assertFalse(verify.meta('The agreement does not specify a renewal fee.'))
        self.assertFalse(verify.meta('raw_decode returns a two-tuple.'))
        self.assertEqual(verify.demeta('The excerpt from array.txt specifies that the agreement is governed by New York law.'),
                         'The agreement is governed by New York law.')
        self.assertIsNone(verify.demeta('The excerpt is irrelevant to the requested comparison.'))


class TestParsing(unittest.TestCase):
    def test_malformed_single_is_rejection(self):
        h = P(LINES)
        for text in ['', 'SUPPORTED', '{"verdict":"SUPPORTED"}', '{"verdict":"SUPPORTED","lines":[0,2]}',
                     '{"verdict":"SUPPORTED","lines":[2,9]}', '{"verdict":"SUPPORTED","lines":["1","2"]}',
                     '```json {"verdict":"SUPPORTED","lines":[1,1]}', '{"verdict":"SUPPORTED","quote":"not in passage"}']:
            self.assertEqual(verify.parse_single(text, h)[0], False, text)
        self.assertTrue(verify.parse_single('{"verdict":"SUPPORTED","lines":[3,3]}', h)[0])
        self.assertFalse(verify.parse_single('{"verdict":"CONTRADICTED","lines":[3,3]}', h)[0])

    def test_batch_validation(self):
        h = P(LINES)
        claims = ['The parser rejects duplicate member names.', 'Object members keep insertion order.']
        ok = json.dumps([dict(id=1, verdict='SUPPORTED', lines=[1, 1]), dict(id=2, verdict='SUPPORTED', lines=[2, 2])])
        self.assertEqual(set(verify.parse_batch(ok, claims, h)), {1, 2})
        self.assertEqual(verify.parse_batch(ok[:-3], claims, h), {})                       # truncated JSON
        self.assertEqual(verify.parse_batch(json.dumps([dict(id=1, verdict='SUPPORTED', lines=[1, 1])]), claims, h), {})  # wrong length
        dup = json.dumps([dict(id=1, verdict='SUPPORTED', lines=[1, 1])] * 2)
        self.assertEqual(verify.parse_batch(dup, claims, h), {})                           # duplicate ids
        bad = json.dumps([dict(id=1, verdict='MAYBE', lines=[1, 1]), dict(id=2, verdict='CONTRADICTED', lines=[0, 0])])
        self.assertEqual(verify.parse_batch(bad, claims, h), {2: (False, '')})             # 1 -> fallback, 2 -> reject
        unrelated = json.dumps([dict(id=1, verdict='SUPPORTED', lines=[4, 4]), dict(id=2, verdict='SUPPORTED', lines=[2, 2])])
        self.assertNotIn(1, verify.parse_batch(unrelated, claims, h))                     # span shares no term -> fallback


class TestVerifier(unittest.TestCase):
    def claims(self):
        return ['The parser rejects duplicate member names in strict mode.',
                'Object members are returned in insertion order by the generator.',
                'The generator returns object members in insertion order.',
                'The parser returns names sorted alphabetically always.']

    def test_batch_and_individual_fallback(self):
        h = P(LINES)
        for mode, expect_fallback in (('ok', 0), ('malformed', 2), ('short', 2), ('dupid', 2)):
            pipe = FakePipe(FakeModel(batch_mode=mode))
            v = verify.Verifier(pipe, adaptive=True)
            res = v.many(self.claims()[1:3], h)
            self.assertEqual(res, {0: True, 1: True}, mode)
            self.assertEqual(v.stats['batch'], 1, mode)
            self.assertEqual(v.stats['fallback'], expect_fallback, mode)

    def test_high_risk_single_and_unsupported(self):
        h = P(LINES)
        pipe = FakePipe(FakeModel())
        v = verify.Verifier(pipe, adaptive=True)
        res = v.many(self.claims(), h)
        self.assertTrue(res[0]); self.assertTrue(res[1]); self.assertTrue(res[2])
        self.assertFalse(res[3])                         # unsupported (and high risk: 'always')
        self.assertEqual((v.stats['single'], v.stats['batch'], v.stats['batch_items']), (1, 1, 3))  # 'always' -> individual

    def test_liar_verifier_fails_closed(self):
        pipe = FakePipe(FakeModel(liar=True))
        v = verify.Verifier(pipe, adaptive=True)
        self.assertFalse(v.check('The parser rejects duplicate member names in strict mode.', P(LINES)))

    def test_cache_scope(self):
        h = P(LINES)
        pipe = FakePipe(FakeModel())
        v = verify.Verifier(pipe, adaptive=True)
        c = 'The parser rejects duplicate member names in strict mode.'
        v.check(c, h); v.check(c, h)
        self.assertEqual(v.stats['cache_hits'], 1)
        self.assertEqual(len(pipe.calls), 1)
        v.check(c, h, question='another question')        # different scope -> new call
        self.assertEqual(len(pipe.calls), 2)
        v2 = verify.Verifier(FakePipe(FakeModel()), adaptive=True)  # new pipeline -> no reuse
        v2.check(c, h)
        self.assertEqual(v2.stats['cache_hits'], 0)

    def test_gate_reject_without_call(self):
        pipe = FakePipe(FakeModel())
        v = verify.Verifier(pipe, adaptive=True)
        self.assertFalse(v.check('The maximum nesting depth is 1024 levels by default.', P(LINES)))
        self.assertEqual(len(pipe.calls), 0)
        self.assertEqual(v.stats['gate_reject'], 1)


class TestDedup(unittest.TestCase):
    def test_relations(self):
        a = 'The cache evicts one third of the entries when full. [S2]'
        self.assertEqual(dedup.relation('The cache evicts one third of the entries when full. [S5]', a), 'exact')
        self.assertEqual(dedup.relation('When full, the cache evicts one third of the entries.', a), 'near')
        self.assertEqual(dedup.relation('The cache evicts one half of the entries when full.', a), 'distinct')   # new number word
        self.assertEqual(dedup.relation('The cache does not evict one third of the entries when full.', a), 'distinct')  # negation
        self.assertEqual(dedup.relation('The cache evicts one third of the entries unless full.', a), 'distinct')  # condition
        self.assertEqual(dedup.relation('The limit is 300 entries by default for the cache.', 'The limit is 3000 entries by default for the cache.'), 'distinct')
        self.assertEqual(dedup.relation('_cull calls popitem when the cache is full.', 'clear calls popitem when the cache is full.'), 'distinct')

    def test_measurement(self):
        r = dedup.repetition(['Alpha beta gamma delta epsilon zeta.', 'Alpha beta gamma delta epsilon zeta again.', 'Completely different words here now.'])
        self.assertEqual((r['rows'], r['repeated']), (3, 1))


CODE = textwrap.dedent('''
    import os
    from collections import OrderedDict

    open("SHOULD_NOT_EXIST.marker", "w").write("executed")

    class Cache:
        def get(self, key):
            return self._data.get(key)

        def set(self, key, value):
            self._data[key] = value

    class Other:
        def get(self, key):
            raise KeyError(key)

    @staticmethod
    def helper_function(x):
        return Cache().get(x)
    ''').lstrip('\n')

CSRC = textwrap.dedent('''
    #define LIMIT 32
    static PyObject *
    scan_once(PyObject *s, Py_ssize_t idx)
    {
        if (idx < 0) {
            return NULL;
        }
        return parse_constant(s, "NaN");
    }

    static int
    other(void) { return LIMIT; }
    ''').lstrip('\n')


class TestCodeIndex(unittest.TestCase):
    def test_python_ast_no_execution(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd(); os.chdir(d)
            try:
                fi = codeindex.index_python('m.py', CODE)
            finally:
                os.chdir(cwd)
            self.assertFalse(os.path.exists(os.path.join(d, 'SHOULD_NOT_EXIST.marker')))
        quals = [s.qual for s in fi.symbols]
        self.assertEqual(quals, ['Cache', 'Cache.get', 'Cache.set', 'Other', 'Other.get', 'helper_function'])
        # Ambiguous name: two definitions, both with original line numbers.
        self.assertEqual([(s.qual, s.start) for s in fi.defs['get']], [('Cache.get', 7), ('Other.get', 14)])
        self.assertEqual(fi.defs['helper_function'][0].start, 17)   # decorator line included
        self.assertIn(('collections', 'OrderedDict'), [(m, n) for _, m, n in fi.imports])
        self.assertIn(19, fi.calls['get'])

    def test_syntax_error_falls_back(self):
        fi = codeindex.index_python('bad.py', 'def broken(:\n  pass\n')
        self.assertEqual(fi.mode, 'lexical')
        self.assertEqual(fi.symbols, [])

    def test_c_structural(self):
        fi = codeindex.index_c('x.c', CSRC)
        self.assertEqual(fi.mode, 'c')
        self.assertEqual([(s.name, s.kind, s.start, s.end) for s in fi.symbols],
                         [('LIMIT', 'macro', 1, 1), ('scan_once', 'cfunc', 2, 9), ('other', 'cfunc', 11, 12)])
        self.assertIn(8, fi.calls['parse_constant'])

    def test_c_unbalanced_falls_back(self):
        fi = codeindex.index_c('y.c', 'static int\nf(void)\n{\n  if (x) {\n')
        self.assertEqual(fi.mode, 'lexical')

    def test_query_identifiers(self):
        ids = codeindex.query_identifiers('Trace raw_decode versus JSONDecoder.decode and loads() handling', known={'decode'})
        self.assertEqual(ids[:3], ['JSONDecoder.decode', 'JSONDecoder', 'decode'])
        self.assertIn('raw_decode', ids); self.assertIn('loads', ids)


class TestCodeFinder(unittest.TestCase):
    def setUp(self):
        self.src = [('m.py', 'code', CODE), ('x.c', 'code', CSRC), ('n.txt', 'tech', '\n'.join(LINES))]
        self.c = Corpus(self.src)

    def test_definition_and_lines(self):
        f = codeseek.CodeFinder(self.c, self.src)
        hits = f.search('m.py', 'Other.get raises KeyError', 2)
        self.assertTrue(any(h.start <= 14 <= h.start + len(h.lines) - 1 for h in hits))
        body = CODE.splitlines()
        for h in hits:   # original line numbers preserved
            self.assertEqual(list(h.lines), body[h.start - 1:h.start - 1 + len(h.lines)])

    def test_non_code_unchanged(self):
        from seek import Finder
        a = Finder(self.c).search('n.txt', 'maximum nesting depth', 2)
        b = codeseek.CodeFinder(self.c, self.src).search('n.txt', 'maximum nesting depth', 2)
        self.assertEqual(a, b)

    def test_heading_align_tech_only(self):
        from retrieval import Passage
        body = ['intro', '', '4.  Objects', '', 'An object has members.', 'more text', 'names SHOULD be unique.', 'x', 'y']
        src = [('r.txt', 'tech', '\n'.join(body)), ('k.txt', 'contract', '\n'.join(body))]
        f = codeseek.CodeFinder(Corpus(src), src)
        h = Passage('r.txt', 'tech', 5, tuple(body[4:9]), 'd')
        x = f.heading_align(h)
        self.assertEqual(x.start, 3)
        self.assertIn('names SHOULD be unique.', x.lines)
        self.assertEqual(list(x.lines), body[2:2 + len(x.lines)])

    def test_rebuild_bodies_from_parts(self):
        f1 = codeseek.CodeFinder(self.c, self.src)
        f2 = codeseek.CodeFinder(self.c)
        self.assertEqual([s.qual for s in f1.code.files['m.py'].symbols], [s.qual for s in f2.code.files['m.py'].symbols])


def chapter_sources():
    lines = []
    for i in range(1, 61):
        lines.append(f'Clause {i} describes obligation number {i} for the licensee in plain terms here.')
    return [('c.txt', 'contract', '\n'.join(lines))]


class TestChapterRecovery(unittest.TestCase):
    def run_report(self, opts, chapter=None, lo=120, hi=200, parts=2):
        old = dict(topics.OPT)
        topics.OPT.update(opts)
        try:
            s = FakeSession(chapter_sources())
            model = FakeModel(chapter=chapter)
            p = topics.Pipeline(s, model, 'test')
            spec = ('contract', 'Summarize the obligations.', [(0, 'obligation licensee clause 3'), (0, 'obligation licensee clause 40')])
            return p.report(spec, ['c.txt'], lo, hi, parts), model
        finally:
            topics.OPT.clear(); topics.OPT.update(old)

    def test_recovers_missing_topic_with_distinct_passage(self):
        seen = []
        def stingy(prompt, lines):
            # First passage per topic yields nothing useful; later passages yield verifiable rows.
            key = lines[0]
            seen.append(key)
            if seen.count(key) == 1 and len(seen) <= 6:
                return 'UNKNOWN'
            return '\n'.join(' '.join(l.split()) for l in lines[:5])
        base, _ = self.run_report(dict(adaptive=True, code=False, recover=False, dedup=True), chapter=stingy)
        seen.clear()
        rec, _ = self.run_report(dict(adaptive=True, code=False, recover=True, dedup=True), chapter=stingy)
        self.assertGreaterEqual(rec['words'], base['words'])
        self.assertTrue(any(e['event'] == 'recover' for e in rec['events']))
        # Every row in the text was accepted by a check.
        accepted = {c['claim'] for c in rec['checks'] if c['accepted']}
        for row in rec['text'].split('\n\n'):
            self.assertIn(row.rsplit(' [S', 1)[0], accepted)
        # Distinct passages used for recovery generation.
        starts = [(e['path'], e['start']) for e in rec['events'] if e['event'] == 'recover']
        self.assertEqual(len(starts), len(set(starts)))
        for ch in rec['chapters']:
            self.assertIn(ch['status'], ('complete', 'incomplete'))

    def test_no_filler_when_nothing_supported(self):
        rep, _ = self.run_report(dict(adaptive=True, code=False, recover=True, dedup=True),
                                 chapter=lambda prompt, lines: 'Completely invented statement about unicorn finances everywhere.')
        self.assertEqual(rep['words'], 0)
        self.assertEqual(rep['status'], 'review')
        self.assertTrue(all(ch['status'] == 'incomplete' for ch in rep['chapters']))
        self.assertTrue(rep['completion']['review_reasons'])
        self.assertLessEqual(sum(ch['recovery_calls'] for ch in rep['chapters']), 2 * topics.RECOVERY_CALLS)

    def test_truncated_chapter_keeps_only_complete_rows(self):
        def cut(prompt, lines):
            return '\n'.join(' '.join(l.split()) for l in lines[:3]) + '\nClause 99 describes an unfinished<<CUT>>'
        rep, _ = self.run_report(dict(adaptive=True, code=False, recover=False, dedup=True), chapter=cut)
        self.assertNotIn('unfinished', rep['text'])
        self.assertGreater(rep['words'], 0)

    def test_spent_topic_not_regenerated(self):
        same = lambda prompt, lines: 'Clause 3 describes obligation number 3 for the licensee in plain terms here.'
        rep, model = self.run_report(dict(adaptive=True, code=False, recover=True, dedup=True), chapter=same, lo=300, hi=400, parts=1)
        gens = [l for l, _ in model.log if l.endswith(('chapter', 'recover'))]
        # bounded: 3 attempts x 2 topics + at most RECOVERY_CALLS recovery generations
        self.assertLessEqual(len(gens), 3 * 2 + topics.RECOVERY_CALLS)
        self.assertEqual(rep['words'], len(rep['text'].split()))
        self.assertEqual(len(rep['text'].split('\n\n')), 1)   # the repeated sentence is kept once

    def test_salient_focus(self):
        items = topics.salient(['The cull uses _cull_frequency and MAX_ENTRIES of 300 entries.', 'See OrderedDict.move_to_end for order.'],
                               covered='The MAX_ENTRIES option is read.')
        self.assertIn('_cull_frequency', items); self.assertIn('300', items); self.assertIn('OrderedDict.move_to_end', items)
        self.assertNotIn('MAX_ENTRIES', items)

    def test_dedup_drops_repeats_keeps_new_numbers(self):
        def repeat(prompt, lines):
            first = ' '.join(lines[0].split())
            return '\n'.join([first, first.replace('plain terms here', 'plain terms here indeed'), ' '.join(lines[1].split())])
        rep, _ = self.run_report(dict(adaptive=True, code=False, recover=False, dedup=True), chapter=repeat)
        rows = rep['text'].split('\n\n')
        self.assertEqual(len(rows), len({dedup.normal(r) for r in rows}))
        self.assertTrue(any(e['event'] == 'dedup' for e in rep['events']))


class TestDistinctPassages(unittest.TestCase):
    def test_overlap_and_distinct(self):
        a = P(['l'] * 10, start=1); b = P(['l'] * 10, start=3); c = P(['l'] * 10, start=9); d = P(['l'] * 10, start=30)
        self.assertAlmostEqual(topics.overlap(a, b), 0.8)
        self.assertEqual(topics.overlap(a, P(['l'] * 10, path='other.txt', start=1)), 0.0)
        self.assertEqual(topics.distinct([b, c, d, d], [a]), [c, d])


class TestParallel(unittest.TestCase):
    def test_parallel_path_verifies_every_row(self):
        from fakes import fake_parallel
        old = dict(topics.OPT)
        topics.OPT.update(adaptive=True, code=False, recover=True, dedup=True)
        try:
            s = FakeSession(chapter_sources())
            model = FakeModel()
            topics.PARALLEL = fake_parallel(model)
            p = topics.Pipeline(s, model, 'par')
            spec = ('contract', 'Summarize.', [(0, 'obligation licensee clause 3'), (0, 'obligation licensee clause 40')])
            rep = p.report(spec, ['c.txt'], 120, 200, 2)
        finally:
            topics.PARALLEL = None
            topics.OPT.clear(); topics.OPT.update(old)
        self.assertGreater(rep['words'], 0)
        self.assertTrue(any(c.get('batch', 1) > 1 for c in rep['calls']))
        accepted = {c['claim'] for c in rep['checks'] if c['accepted']}
        for row in rep['text'].split('\n\n'):
            self.assertIn(row.rsplit(' [S', 1)[0], accepted)
        self.assertLessEqual(rep['words'], 200)


class TestStream(unittest.TestCase):
    def run_report(self, stream):
        from fakes import fake_parallel, fake_stream
        old = dict(topics.OPT)
        topics.OPT.update(adaptive=True, code=True, recover=True, dedup=True)
        try:
            src = chapter_sources() + [('m.py', 'code', CODE), ('x.c', 'code', CSRC)]
            s = FakeSession(src); model = FakeModel()
            topics.PARALLEL = fake_parallel(model)
            topics.STREAM = fake_stream(model) if stream else None
            p = topics.Pipeline(s, model, 'st')
            return p.report(('contract', 'Summarize.', [(0, 'obligation clause 3'), (1, 'Other.get KeyError'), (2, 'scan_once parse_constant'), (0, 'licensee clause 12')]),
                            ['c.txt', 'm.py', 'x.c'], 150, 260, 2)
        finally:
            topics.PARALLEL = None; topics.STREAM = None
            topics.OPT.clear(); topics.OPT.update(old)

    def test_stream_same_report_as_waves(self):
        a = self.run_report(False); b = self.run_report(True)
        self.assertEqual(a['text'], b['text'])
        self.assertTrue(any(c.get('stream') for c in b['calls']))
        accepted = {c['claim'] for c in b['checks'] if c['accepted']}
        for row in b['text'].split('\n\n'):
            if row: self.assertIn(row.rsplit(' [S', 1)[0], accepted)


class TestCodeEcho(unittest.TestCase):
    def test_unusable_code(self):
        from retrieval import Passage
        p = topics.Pipeline.__new__(topics.Pipeline)
        code = Passage('m.py', 'code', 1, ('def f(x):', '    return x'), 'd')
        text = Passage('n.txt', 'tech', 1, ('Some text.',), 'd')
        self.assertTrue(p.unusable_code(code, 'UNKNOWN'))
        self.assertTrue(p.unusable_code(code, 'def f(x):\n    return x'))
        self.assertFalse(p.unusable_code(code, 'The function f returns its argument x unchanged.'))
        self.assertFalse(p.unusable_code(code, 'UNKNOWN-RETRIED'))
        self.assertFalse(p.unusable_code(text, 'def f(x):'))
        echo = 'def on_commit(func, using=None):\n    """\n    Register func to be called when the transaction commits.\n    """\n    get_connection(using).on_commit(func)'
        self.assertTrue(p.unusable_code(code, echo))
        self.assertFalse(p.unusable_code(code, 'on_commit registers func to run after the transaction commits.\nIt looks up the connection with get_connection(using).'))


class TestEchoAndLimit(unittest.TestCase):
    def test_echo_rows_skipped(self):
        from retrieval import Passage
        p = topics.Pipeline.__new__(topics.Pipeline)
        blank = Passage('', None, 1, (), '')
        p.echo_text = topics.normalize(p.gen_prompt(blank, 'Write a review memo comparing the two contracts.', 'nonrenewal notice', 52, [], 0).split('END EXCERPT', 1)[1]).casefold()
        self.assertTrue(p.echo('Report brief: Write a review memo comparing the two contracts.'))
        self.assertTrue(p.echo('Write only the subsection on nonrenewal notice.'))
        self.assertFalse(p.echo('The franchisee must give written notice twelve months before expiry.'))
        self.assertEqual(p.candidate_rows('Report brief: Write a review memo comparing the two contracts.\nThe franchisee must give written notice twelve months before expiry.'),
                         ['The franchisee must give written notice twelve months before expiry.'])

    def test_limits(self):
        self.assertEqual(topics.asked(100, False), 120)
        self.assertEqual(topics.asked(100, True), 150)
        self.assertEqual(topics.asked(417, True), 497)
        self.assertEqual(topics.gen_limit(100, True), 320)
        self.assertEqual(topics.gen_limit(2000, True), 1080)

    def test_previous_material_untagged(self):
        from retrieval import Passage
        p = topics.Pipeline.__new__(topics.Pipeline)
        h = Passage('a.txt', 'tech', 1, ('x',), 'd')
        s = p.gen_prompt(h, 'Task.', 'q', 60, ['Row one is here. [S1]', 'Row two. [S12]'], 1)
        self.assertIn('Already covered, do not repeat:\nRow one is here. Row two.', s)
        self.assertNotIn('[S', s)


class TestSplitPrompt(unittest.TestCase):
    def test_split_layout_block_aligned(self):
        from stable import BLOCK
        class Tok:
            def encode(self, s, add_special_tokens=False): return [100 + (ord(c) % 50) for c in s]
        class Doc:
            prefix = tuple([7] * BLOCK); end_tokens = (4, 34, 35); question_limit = 4096
        class S: pass
        s = S(); s.doc = Doc(); s.tok = Tok()
        p = topics.Pipeline.__new__(topics.Pipeline); p.s = s
        shared, tail = verify.single_split('The parser rejects duplicates.', P(LINES))
        ids = p.ids((shared, tail), 220)
        a = len(Tok().encode('\nQUESTION\n' + shared))
        shared_len = a + (-a) % BLOCK
        self.assertEqual((BLOCK + shared_len) % BLOCK, 0)
        ids2 = p.ids(verify.single_split('Another claim about order.', P(LINES)), 220)
        self.assertEqual(ids[:BLOCK + shared_len], ids2[:BLOCK + shared_len])   # identical block-aligned prefix
        self.assertNotEqual(ids, ids2)


class TestBaselineEquivalence(unittest.TestCase):
    """All switches off must reproduce the phase-1 module's request sequence exactly."""
    def test_same_sequence_as_phase1(self):
        base_src = os.environ.get('PHASE1_SRC', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'results', 'phase1-baseline', 'src'))
        if not os.path.isdir(base_src):
            self.skipTest('phase-1 sources not available')
        code = textwrap.dedent(f'''
            import sys,json
            sys.path.insert(0,{os.path.dirname(__file__)!r})
            from fakes import FakeModel,FakeSession
            sys.path.insert(0,sys.argv[1])
            import topics
            assert topics.__file__.startswith(sys.argv[1]),topics.__file__
            from test_phase2 import chapter_sources
            s=FakeSession(chapter_sources());m=FakeModel()
            p=topics.Pipeline(s,m,'eq')
            r=p.report(('contract','Summarize.',[(0,'obligation clause 3'),(0,'obligation clause 40'),(0,'licensee clause 12')]),['c.txt'],120,200,2)
            b=topics.Pipeline(s,m,'eqb').brief('c.txt','In c.txt, what does clause 7 describe?')
            print(json.dumps([m.log,r['text'],b]))
        ''')
        outs = []
        for path in (base_src, SRC):
            env = dict(os.environ, PYTHONPATH='')
            # fakes.py inserts SRC first; put the module under test before it.
            out = subprocess.run([sys.executable, '-c', code, os.path.abspath(path)],
                                 capture_output=True, text=True, env=env, cwd=path)
            self.assertEqual(out.returncode, 0, out.stderr[-2000:])
            outs.append(out.stdout)
        self.assertEqual(outs[0], outs[1])


class TestRankDeterminism(unittest.TestCase):
    """Two processes with different hash seeds must make identical decisions (ranks must agree)."""
    def test_hash_seed_independent(self):
        code = textwrap.dedent(f'''
            import sys,json
            sys.path.insert(0,{os.path.dirname(__file__)!r})
            from fakes import FakeModel,FakeSession
            import topics
            from test_phase2 import chapter_sources, CODE, CSRC
            topics.OPT.update(adaptive=True,code=True,recover=True,dedup=True)
            from fakes import fake_parallel
            src=chapter_sources()+[('m.py','code',CODE),('x.c','code',CSRC)]
            s=FakeSession(src);m=FakeModel();topics.PARALLEL=fake_parallel(m)
            r=topics.Pipeline(s,m,'det').report(('contract','Summarize.',[(0,'obligation clause 3'),(1,'Other.get KeyError'),(2,'scan_once parse_constant')]),['c.txt','m.py','x.c'],150,260,2)
            print(json.dumps([m.log,r['text'],r['verification'],r['events']],sort_keys=True))
        ''')
        outs = set()
        for seed in ('0', '1', '12345'):
            out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                                 env=dict(os.environ, PYTHONHASHSEED=seed), cwd=os.path.dirname(__file__))
            self.assertEqual(out.returncode, 0, out.stderr[-2000:])
            outs.add(out.stdout)
        self.assertEqual(len(outs), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
