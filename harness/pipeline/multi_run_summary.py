"""Combine replicate runs (each ingested with ingest.sh) into one table with per-run values, mean and range."""
import csv,json,sys,statistics,glob
from pathlib import Path
RAW=Path('/work/p2/raw')
def summ(tag):
    out={}
    p=RAW/tag/'an'/'summary.csv'
    if not p.exists():return out
    for r in csv.DictReader(open(p)):out[(r['profile'],r['tokens'])]=r
    for r in csv.DictReader(open(RAW/tag/'an'/'long.csv')):
        if r['case'].startswith('deep'):out[(r['profile'],'deep')]=r
    for r in csv.DictReader(open(RAW/tag/'an'/'heldout.csv')) if (RAW/tag/'an'/'heldout.csv').exists() else []:
        out.setdefault((r['profile'],'held'),[]).append(r)
    return out
def table(groups):
    rows=[]
    for label,tags in groups:
        S=[summ(t) for t in tags];S=[s for s in S if s]
        if not S:continue
        prof=next(iter(S[0]))[0]
        for n in ('262144','1000000'):
            vals=[s[(prof,n)] for s in S if (prof,n) in s]
            def m(k,f=float):
                xs=[f(v[k]) for v in vals];return xs
            row=dict(config=label,profile=prof,tokens=n,runs=len(vals))
            for k in ('short_new','links','in_range','all_chapters','long_seconds','long_judge_calls','repetition'):
                xs=m(k);row[k]='/'.join(f'{x:g}' for x in xs);row[k+'_mean']=round(statistics.mean(xs),2)
            row['phase1_links']=vals[0]['old_links'];row['phase1_in_range']=vals[0]['old_in_range'];row['phase1_all_chapters']=vals[0]['old_all_chapters']
            row['phase1_long_seconds']=vals[0]['long_old_seconds'];row['phase1_short']=vals[0]['short_old'];row['phase1_repetition']=vals[0]['old_repetition']
            row['anchors']=vals[0]['anchors']
            rows.append(row)
        d=[s[(prof,'deep')] for s in S if (prof,'deep') in s]
        if d:rows.append(dict(config=label,profile=prof,tokens='deep',runs=len(d),words='/'.join(x['words'] for x in d),links='/'.join(x['links'] for x in d),
                              long_seconds='/'.join(x['seconds'] for x in d),phase1_words=d[0]['old_words'],phase1_links=d[0]['old_links'],phase1_long_seconds=d[0]['old_seconds']))
        h=[s[(prof,'held')] for s in S if (prof,'held') in s]
        if h:
            rows.append(dict(config=label,profile=prof,tokens='heldout',runs=len(h),
              held_short='/'.join(str(sum(r['correct']=='True' for r in x if 'short' in r['case'])) for x in h),
              held_long_p2='/'.join(f"{r['words']}w,{r['links']}l,{r['seconds']}s" for x in h for r in x if r['case']=='held-long-p2-encoder'),
              held_long_p1_same_run='/'.join(f"{r['words']}w,{r['links']}l,{r['seconds']}s" for x in h for r in x if r['case']=='held-long-p1-encoder')))
    return rows
if __name__=='__main__':
    groups=[('it4 eager (pipeline only)',['it4']),('it5 graphs',['speed5a']),('it6 graphs+parallel Speed',['speed6a','speed6b']),
            ('it6 graphs+parallel Precision',['prec6a','prec6b']),('it7 Speed',['speed7a']),('it8 Speed',['speed8a','speed8b']),('it8 Precision',['prec8a','prec8b'])]
    rows=table(groups)
    keys=[];[keys.extend(k for k in r if k not in keys) for r in rows]
    w=csv.DictWriter(open(sys.argv[1],'w',newline=''),fieldnames=keys);w.writeheader();w.writerows(rows)
    for r in rows:print({k:v for k,v in r.items() if not k.endswith('_mean')})
