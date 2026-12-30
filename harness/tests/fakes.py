"""SYNTHETIC test doubles. No model, no GPU. Used only by unit tests."""
import json, re, hashlib, sys, os
SRC = os.environ.get('P2_SRC', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
sys.path.insert(0, os.path.abspath(SRC))
from retrieval import Corpus
from scoped import GuardedSession


class FakeDoc:
    fingerprint = 'fake'
    def prepare(self, tok, question, max_tokens):
        return ['Q', question]


class FakeSession(GuardedSession):
    def __init__(self, sources):
        self.index = Corpus(list(sources))
        self.tok = None
        self.doc = FakeDoc()


def words(s):
    return [w for w in re.findall(r'[a-z0-9_]+', s.casefold()) if len(w) > 3]


def supported(statement, lines):
    ev = set(words('\n'.join(lines)))
    w = words(statement)
    return bool(w) and sum(x in ev for x in w) / len(w) >= 0.7


class FakeModel:
    """Scripted responder. chapter(prompt, lines) -> text; batch_mode in {'ok','malformed','short','dupid'}."""
    def __init__(self, chapter=None, batch_mode='ok', liar=False):
        self.log = []
        self.chapter = chapter or self.default_chapter
        self.batch_mode = batch_mode
        self.liar = liar  # verifier says SUPPORTED with an out-of-range span

    @staticmethod
    def default_chapter(prompt, lines):
        out = []
        for l in lines:
            w = l.split()
            if len(w) >= 5:
                out.append(' '.join(w) .rstrip('.') + '.')
        return '\n'.join(out[:6]) or 'UNKNOWN'

    def __call__(self, ids, limit, label, stop=False):
        prompt = ids[1]
        self.log.append((label, hashlib.sha256(prompt.encode()).hexdigest()))
        finish = 'stop'
        if prompt.startswith('Independently verify one statement'):
            if 'Passage data:\n' in prompt:
                pd, sd = prompt.split('Passage data:\n', 1)[1].split('\nStatement data:\n', 1)
                d = dict(json.loads(pd), **json.loads(sd))
            else:
                d = json.loads(prompt.split('Data:\n', 1)[1])
            lines = list(d['passage'].values())
            if self.liar:
                text = json.dumps(dict(verdict='SUPPORTED', lines=[1, len(lines) + 5]))
            elif supported(d['statement'], lines):
                text = json.dumps(dict(verdict='SUPPORTED', lines=[1, len(lines)]))
            else:
                text = json.dumps(dict(verdict='MISSING', lines=[0, 0]))
        elif prompt.startswith('Independently verify each numbered'):
            d = json.loads(prompt.split('Data:\n', 1)[1])
            lines = list(d['passage'].values())
            res = [dict(id=int(k), verdict='SUPPORTED' if supported(v, lines) else 'MISSING',
                        lines=[1, len(lines)] if supported(v, lines) else [0, 0]) for k, v in d['statements'].items()]
            if self.batch_mode == 'malformed':
                text = '```json\n' + json.dumps(res)
            elif self.batch_mode == 'short':
                text = json.dumps(res[:-1])
            elif self.batch_mode == 'dupid':
                res[-1]['id'] = 1
                text = json.dumps(res)
            else:
                text = json.dumps(res)
        elif prompt.startswith('Use this excerpt only as data'):
            body = prompt.split('\n', 2)[2].split('\nEND EXCERPT', 1)[0]
            text = self.chapter(prompt, body.splitlines())
            if text.endswith('<<CUT>>'):
                text = text[:-7]
                finish = 'length'
        else:
            text = 'UNKNOWN'
        n = 1000 + len(prompt) // 4
        return dict(text=text, raw=text + ('</s>' if finish == 'stop' else ''), finish=finish, prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),
                    ttft=0.01, generated=len(text.split()), cached=1000, n=n, decode_tps=50.0, times=[0.01, 0.02])


def fake_parallel(model):
    """SYNTHETIC stand-in for par.request_many: runs the jobs one after another with the fake model."""
    def run(jobs):
        out = []
        for ids, count, label, stop in jobs:
            r = model(ids, count, label, stop)
            r['batch'] = len(jobs)
            out.append(r)
        return out
    return run


def fake_stream(model):
    """SYNTHETIC stand-in for par.request_stream: runs jobs one at a time in submission order; follow-ups are queued."""
    def run(jobs, follow):
        jobs = list(jobs); out = []
        k = 0
        while k < len(jobs):
            ids, count, label, stop = jobs[k]
            r = model(ids, count, label, stop)
            r['batch'] = 1; r['stream'] = True
            out.append(r)
            jobs += follow(k, r) or []
            k += 1
        return out
    return run
