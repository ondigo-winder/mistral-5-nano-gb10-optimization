"""Phase-2 analysis. Usage: python compare2.py BASELINE_DIR RESULT_DIR OUT_DIR
BASELINE_DIR has Precision/details and Speed/details (phase-1 archive). RESULT_DIR has <profile>/<rank>/ raw
output of each rank. Rank 0 is reported; ranks 1-3 must be identical (they are one TP4 model, not samples)."""
import json, csv, sys, statistics, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from audit import audit
from dedup import repetition

PROFILES = {'precision': 'Precision', 'speed': 'Speed'}
SAME = ('text', 'review', 'status', 'checks', 'fingerprint', 'prompt_hash', 'words', 'correct')


def load(d):
    return {p.name: json.loads(p.read_text()) for p in sorted(Path(d).glob('*.json'))}


def rank_check(root):
    ranks = [load(root / str(i)) for i in range(4)]
    issues = []
    for name, r0 in ranks[0].items():
        for i in range(1, 4):
            x = ranks[i].get(name)
            if x is None:
                issues.append(f'{name}: missing on rank {i}')
                continue
            if x.get('rank') != i:
                issues.append(f'{name}: rank field {x.get("rank")} on rank {i}')
            for k in SAME:
                if x.get(k) != r0.get(k):
                    issues.append(f'{name}: {k} differs on rank {i}')
            if [c['prompt_hash'] for c in x.get('calls', [])] != [c['prompt_hash'] for c in r0.get('calls', [])]:
                issues.append(f'{name}: call sequence differs on rank {i}')
    return ranks[0], issues, sum(len(r) for r in ranks)


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def pct(xs, q):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    return round(xs[f] + (xs[c] - xs[f]) * (k - f), 3)


def judges(r):
    return [c for c in r.get('calls', []) if c['stage'].startswith('judge')]


def anchors_of(r):
    if r.get('anchors'):
        return r['anchors']
    # Phase-1 detail files keep shortened source maps (path, start, end): rebuild the span length only.
    src = [dict(h, lines=h['lines'] if 'lines' in h else [None] * (h['end'] - h['start'] + 1)) for h in r['sources']]
    return audit(dict(r, sources=src))


def linked(r):
    return sum(a['linked'] for a in anchors_of(r))


def found(r):
    return sum(a['retrieved'] for a in anchors_of(r))


def rows_of(r):
    return [s for s in r['text'].split('\n\n') if s.strip()]


def long_row(profile, name, new, old):
    lo, hi = (2200, 2800) if name.startswith('deep') else (850, 1100)
    jn, jo = judges(new), judges(old)
    vs = new.get('verification', {})
    return dict(profile=profile, case=name[:-5], old_seconds=round(old['elapsed'], 2), seconds=round(new['elapsed'], 2),
                old_calls=len(old['calls']), calls=len(new['calls']), old_judge_calls=len(jo), judge_calls=len(jn),
                old_judge_tokens=sum(c['generated'] for c in jo), judge_tokens=sum(c['generated'] for c in jn),
                old_judge_seconds=round(sum(c['seconds'] or 0 for c in jo), 1), judge_seconds=round(sum(c['seconds'] or 0 for c in jn), 1),
                batch_calls=vs.get('batch'), batch_items=vs.get('batch_items'), fallbacks=vs.get('fallback'), gate_rejects=vs.get('gate_reject'),
                cache_hits=vs.get('cache_hits'), accepted=sum(c['accepted'] for c in new['checks']), rejected=sum(not c['accepted'] for c in new['checks']),
                old_accepted=sum(c['accepted'] for c in old['checks']),
                old_words=old['words'], words=new['words'], old_in_range=lo <= old['words'] <= hi, in_range=lo <= new['words'] <= hi,
                old_all_chapters=not old['gaps'] and lo <= old['words'] <= hi, all_chapters=not new['gaps'] and lo <= new['words'] <= hi,
                chapter_words='/'.join(map(str, new['chapter_words'])), old_chapter_words='/'.join(map(str, old['chapter_words'])),
                status=new['status'], old_links=linked(old), links=linked(new), old_found=found(old), found=found(new),
                old_repetition=round(repetition(rows_of(old))['rate'], 3), repetition=round(repetition(rows_of(new))['rate'], 3),
                recovery_calls=sum(c.get('recovery_calls', 0) for c in new.get('chapters', [])),
                dedup_drops=sum(e['event'] == 'dedup' for e in new.get('events', [])))


def main(base, res, outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    summary, shorts, longs, cold, sweeps, caps, held, ab, rankinfo, lat = [], [], [], [], [], [], [], [], [], []
    for prof, Prof in PROFILES.items():
        if not (res / prof / '0').exists():
            continue
        new, issues, nrec = rank_check(res / prof)
        rankinfo.append(dict(profile=Prof, records_per_rank=len(new), records_total=nrec, mismatches=len(issues), issues=issues[:50]))
        old = load(base / Prof / 'details')
        for name in ('prime1000000.json', 'prime262144.json', 'codeprime1000000.json'):
            if name in new:
                n, o = new[name], old[name]
                cold.append(dict(profile=Prof, name=name[:-5], fingerprint_match=n['fingerprint'] == o['fingerprint'], tokens=n['n'],
                                 old_ttft=round(o['ttft'], 2), ttft=round(n['ttft'], 2), prefill_tps=round(n['prefill_tps'], 1),
                                 torch_allocated_gib=round(n['allocated'] / 2**30, 2), torch_reserved_gib=round(n['reserved'] / 2**30, 2),
                                 min_mem_available_gib=round(n['minAvailable'] / 2**30, 2)))
        for name in sorted(new):
            if name.startswith('short-'):
                n, o = new[name], old[name]
                assert n['q'] == o['q'], name
                shorts.append(dict(profile=Prof, case=name[:-5], old_correct=o['correct'], correct=n['correct'], status=n['review']['status'],
                                   old_seconds=round(o['elapsed'], 2), seconds=round(n['elapsed'], 2), calls=len(n['calls']), judge_calls=len(judges(n))))
            elif name.startswith(('long-', 'deep-')):
                assert new[name]['q'] == old[name]['q'], name
                longs.append(long_row(Prof, name, new[name], old[name]))
            elif name.startswith('held-short'):
                n = new[name]
                held.append(dict(profile=Prof, case=name[:-5], kind='short', correct=n['correct'], expected=n['expected'], status=n['review']['status'],
                                 seconds=round(n['elapsed'], 2), calls=len(n['calls'])))
            elif name.startswith('held-long'):
                n = new[name]
                held.append(dict(profile=Prof, case=name[:-5], kind='long', words=n['words'], status=n['status'], seconds=round(n['elapsed'], 2),
                                 calls=len(n['calls']), judge_calls=len(judges(n)), links=sum(a['linked'] for a in n['anchors']),
                                 found=sum(a['retrieved'] for a in n['anchors']), anchors=len(n['anchors']), chapter_words='/'.join(map(str, n['chapter_words'])),
                                 repetition=round(repetition(rows_of(n))['rate'], 3)))
            elif name.startswith('ab-'):
                n = new[name]
                ab.append(dict(profile=Prof, case=name[:-5], words=n['words'], status=n['status'], seconds=round(n['elapsed'], 2), calls=len(n['calls']),
                               judge_calls=len(judges(n)), links=sum(a['linked'] for a in n['anchors']), found=sum(a['retrieved'] for a in n['anchors']),
                               chapter_words='/'.join(map(str, n['chapter_words'])), repetition=round(repetition(rows_of(n))['rate'], 3),
                               prompt_hashes=[c['prompt_hash'] for c in n['calls']]))
            elif name.startswith('sweep-'):
                s = new[name]
                sweeps.append(dict(profile=Prof, n=s['n'], used_tokens=s['used'], files=s['files'], cold_ttft=round(s['cold']['ttft'], 2),
                                   cold_prefill_tps=round(s['cold']['prefill_tps'], 1), warm_ttft=round(s['warm']['ttft'], 3), warm_cached=s['warm']['cached'],
                                   decode_tps=round(s['decode']['decode_tps'], 2), decode_generated=s['decode']['generated'],
                                   torch_allocated_gib=round(s['decode']['allocated'] / 2**30, 2), min_mem_available_gib=round(s['decode']['minAvailable'] / 2**30, 2),
                                   shorts_correct=sum(x['correct'] for x in s['shorts']), shorts=len(s['shorts'])))
            elif name.startswith(('capacity', 'natural')):
                c = new[name]
                caps.append(dict(profile=Prof, name=name[:-5], **{k: c.get(k) for k in ('n', 'generated', 'total_tokens', 'finish', 'ttft', 'decode_tps',
                                 'first_eos_token_approx', 'cached', 'words', 'status', 'prompt', 'max_tokens')},
                                 torch_allocated_gib=round(c['allocated'] / 2**30, 2) if 'allocated' in c else None,
                                 min_mem_available_gib=round(c['minAvailable'] / 2**30, 2) if 'minAvailable' in c else None,
                                 repetition=round(c['repetition']['rate'], 3) if 'repetition' in c else None))
        # Latency per stage over all phase-2 records (rank 0), same stages as phase 1 for comparison.
        for label, recs in (('new', new), ('old', old)):
            calls = [c for nm, r in recs.items() if nm.startswith(('short-', 'long-', 'deep-')) for c in r.get('calls', [])]
            for stage in sorted({c['stage'] for c in calls}):
                cs = [c for c in calls if c['stage'] == stage]
                lat.append(dict(profile=Prof, run=label, stage=stage, calls=len(cs), p50_seconds=pct([c['seconds'] for c in cs], .5),
                                p95_seconds=pct([c['seconds'] for c in cs], .95), median_ttft=pct([c['ttft'] for c in cs], .5),
                                median_decode_tps=pct([c['decode_tps'] for c in cs], .5), generated_tokens=sum(c['generated'] for c in cs)))
        for n in (262144, 1000000):
            ss = [r for r in shorts if r['profile'] == Prof and f'-{n}-' in r['case']]
            ls = [r for r in longs if r['profile'] == Prof and f'-{n}-' in r['case'] and r['case'].startswith('long')]
            if not ss:
                continue
            summary.append(dict(profile=Prof, tokens=n, short_old=sum(r['old_correct'] for r in ss), short_new=sum(r['correct'] for r in ss), short_n=len(ss),
                                reports=len(ls), old_links=sum(r['old_links'] for r in ls), links=sum(r['links'] for r in ls), anchors=6 * len(ls),
                                old_found=sum(r['old_found'] for r in ls), found=sum(r['found'] for r in ls),
                                old_in_range=sum(r['old_in_range'] for r in ls), in_range=sum(r['in_range'] for r in ls),
                                old_all_chapters=sum(r['old_all_chapters'] for r in ls), all_chapters=sum(r['all_chapters'] for r in ls),
                                short_old_seconds=med([r['old_seconds'] for r in ss]), short_seconds=med([r['seconds'] for r in ss]),
                                long_old_seconds=med([r['old_seconds'] for r in ls]), long_seconds=med([r['seconds'] for r in ls]),
                                long_old_calls=med([r['old_calls'] for r in ls]), long_calls=med([r['calls'] for r in ls]),
                                long_old_judge_calls=med([r['old_judge_calls'] for r in ls]), long_judge_calls=med([r['judge_calls'] for r in ls]),
                                old_repetition=med([r['old_repetition'] for r in ls]), repetition=med([r['repetition'] for r in ls])))
    def write(name, rows):
        if not rows:
            return
        keys = []
        for r in rows:
            keys += [k for k in r if k not in keys]
        with (outdir / name).open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows([{k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()} for r in rows])
    for name, rows in (('summary.csv', summary), ('short.csv', shorts), ('long.csv', longs), ('cold.csv', cold), ('sweep.csv', sweeps),
                       ('capacity.csv', caps), ('heldout.csv', held), ('ablations.csv', ab), ('latency.csv', lat)):
        write(name, rows)
    (outdir / 'rank-checks.json').write_text(json.dumps(rankinfo, indent=1))
    return dict(summary=summary, rank=rankinfo)


if __name__ == '__main__':
    r = main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    print(json.dumps(r, indent=1)[:4000])
