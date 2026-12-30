"""Offline grading of the reasoning-effort A/B (round 6). Generated code runs only here, in an isolated sandbox:
no network (unshare -rn), CPU/memory limits, throw-away directory, 10 s timeout."""
import json, re, ast, os, sys, subprocess, tempfile, collections, statistics, csv

GOLD = json.load(open('/work/p6/gold.json'))
LIMITS = "import resource;resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))\n"


def run(code, timeout=12):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'prog.py')
        open(p, 'w').write(LIMITS + code)
        try:
            r = subprocess.run(['unshare', '-rn', sys.executable, '-I', p], cwd=d, capture_output=True, text=True, timeout=timeout)
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            return False


def blocks(ans):
    return re.findall(r'```(?:python|py)?\s*\n(.*?)```', ans, re.S)


def code_of(ans, entry=None):
    bs = blocks(ans)
    if entry:
        bs2 = [b for b in bs if re.search(r'def\s+' + re.escape(entry) + r'\s*\(', b)]
        if bs2:
            return bs2[-1]
    return bs[-1] if bs else ans


def imports_of(prompt):
    return '\n'.join(l for l in prompt.splitlines() if l.startswith(('import ', 'from ')))


def norm(s):
    return re.sub(r'\s+', '', s.strip().rstrip(';'))


def grade(r):
    g = GOLD[r['id']]
    a = r['answer']
    if r['set'] == 'bugfix':
        line_ok = fix_ok = False
        starts = [m.start() for m in re.finditer(r'\{\s*"line"', a)]
        o = None
        for st in reversed(starts):
            try:
                o = json.JSONDecoder().raw_decode(a[st:])[0]
                break
            except Exception:
                continue
        if o is not None:
            try:
                line_ok = int(o.get('line', -1)) == g['line']
                fix_ok = line_ok and norm(str(o.get('fixed', ''))) == norm(g['original'])
            except Exception:
                pass
        return dict(ok=fix_ok, line_ok=line_ok)
    if r['set'] == 'humaneval':
        code = code_of(a, g['entry'])
        prog = imports_of(g['prompt']) + '\n' + code + '\n\n' + g['test'] + f"\ncheck({g['entry']})\n"
        return dict(ok=run(prog))
    if r['set'] == 'mbpp':
        code = code_of(a)
        prog = '\n'.join(g['imports']) + '\n' + code + '\n\n' + '\n'.join(g['tests']) + '\n'
        return dict(ok=run(prog))
    if r['set'] == 'predict':
        m = re.findall(r'ANSWER:\s*(.+)', a)
        if not m:
            return dict(ok=False)
        got = m[-1].strip().strip('`').strip()
        exp = g['expected']
        ok = got == exp
        if not ok:
            try:
                ok = ast.literal_eval(got) == ast.literal_eval(exp)
            except Exception:
                ok = False
        return dict(ok=ok)


def main(resdir, out_csv):
    rows = []
    summ = {}
    for effort in ('low', 'high', 'max'):
        p = f'{resdir}/ab-{effort}.json'
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        per = collections.defaultdict(list)
        for r in d['results']:
            g = grade(r)
            row = dict(effort=effort, id=r['id'], set=r['set'], ok=g['ok'], line_ok=g.get('line_ok'), gen=r['gen'], finish=r['finish'],
                       seconds=round(r['seconds'], 2), think_chars=r['think_chars'])
            rows.append(row)
            per[r['set']].append(row)
        s = dict(wall_s=round(d['summary']['wall_s']), gen_mean=round(d['summary']['gen_mean']), truncated=d['summary']['truncated'])
        allr = [x for v in per.values() for x in v]
        s['overall'] = f"{sum(x['ok'] for x in allr)}/{len(allr)}"
        for k, v in per.items():
            s[k] = f"{sum(x['ok'] for x in v)}/{len(v)}"
            s[k + '_gen_mean'] = round(statistics.mean(x['gen'] for x in v))
        if per.get('bugfix'):
            s['bugfix_line_only'] = f"{sum(bool(x['line_ok']) for x in per['bugfix'])}/{len(per['bugfix'])}"
        summ[effort] = s
    with open(out_csv, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    for e, s in summ.items():
        print(e, s)
    # paired comparison per task (same prompt and seed)
    by = collections.defaultdict(dict)
    for r in rows:
        by[r['id']][r['effort']] = r['ok']
    for a, b in (('low', 'high'), ('high', 'max'), ('low', 'max')):
        both = [v for v in by.values() if a in v and b in v]
        if both:
            print(f'{a} vs {b}: only {a} correct {sum(v[a] and not v[b] for v in both)}, only {b} correct {sum(v[b] and not v[a] for v in both)}, both {sum(v[a] and v[b] for v in both)}, neither {sum(not v[a] and not v[b] for v in both)}')
    json.dump(summ, open(out_csv.replace('.csv', '-summary.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
