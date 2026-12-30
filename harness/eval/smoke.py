"""SYNTHETIC smoke: full pipeline over the real input corpora with the fake model (no GPU)."""
import sys,json,gzip,time
sys.path.insert(0,'../tests');sys.path.insert(0,'../src')
from fakes import FakeModel,FakeSession
import topics
from cases import briefs,reviews,paths,cases
B='/work/overdracht/baseline/Precision/details/'
def sess(gz,prime):
    rows={p:(p,k,s) for p,k,s in json.loads(gzip.open(gz).read())}
    return FakeSession([rows[p] for p in json.load(open(B+prime))['paths']])
topics.OPT.update(adaptive=True,code=True,recover=True,dedup=True)
t=time.time()
s=sess('../inputs/real.gz','prime1000000.json')
for spec in briefs:
    r=topics.Pipeline(s,FakeModel(),'smoke-'+spec[0]).report(spec,paths)
    print(spec[0],r['words'],r['status'],len(r['calls']),r['verification']['batch'],r['verification']['gate_reject'],r['repetition']['rate'])
for i,(p,q,g) in enumerate(cases[:5]):
    print(topics.Pipeline(s,FakeModel(),'b').brief(paths[p],'In '+paths[p]+', '+q)['status'])
c=sess('../inputs/code.gz','codeprime1000000.json')
codepaths=[a[0] for a in json.loads(gzip.open('../inputs/code.gz').read())]
for spec in reviews:
    r=topics.Pipeline(c,FakeModel(),'smoke-'+spec[0]).report(spec,codepaths)
    print(spec[0],r['words'],r['status'],len(r['calls']),r['finder'])
r=topics.Pipeline(c,FakeModel(),'deep').report(reviews[1],codepaths,2200,2800,6)
print('deep',r['words'],[ch['words'] for ch in r['chapters']],len(r['calls']))
print('seconds',round(time.time()-t,1))
