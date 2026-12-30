"""Offline retrieval recall (CPU only, no model). Gold anchors are used ONLY for scoring here."""
import json,gzip,sys
sys.path.insert(0,'/work/p2/src')
from retrieval import Corpus
from seek import Finder
from codeseek import CodeFinder
from cases import briefs,reviews,paths
from audit import anchors
B='/work/overdracht/baseline/Precision/details/'
def corpus(gz,prime):
    rows={p:(p,k,s) for p,k,s in json.loads(gzip.open(gz).read())}
    order=json.load(open(B+prime))['paths']
    src=[rows[p] for p in order]
    return Corpus(src),src
def options(f,specs_queries,files):
    out=[]
    for p,q in specs_queries:
        main=f.initial([(p,q)],files)
        more=f.search(files[p],q,3)
        out.append(list(dict.fromkeys(main+more)))
    return out
def score(opts,tag):
    first=anyhit=0
    for path,line,_ in anchors[tag]:
        cov=lambda h:h.path.endswith(path) and h.start<=line<h.start+len(h.lines)
        anyhit+=any(cov(h) for o in opts for h in o)
        first+=any(cov(o[0]) for o in opts if o)
    return first,anyhit
def run(label,gz,prime,specs,files):
    c,src=corpus(gz,prime)
    res=[]
    for name,F in (('baseline',lambda:Finder(c)),('code-aware',lambda:CodeFinder(c,src))):
        f=F();tot=[0,0,0]
        for tag,task,qs in specs:
            a,b=score(options(f,qs,files),tag);tot[0]+=a;tot[1]+=b;tot[2]+=6
            res.append(dict(set=label,finder=name,report=tag,first_option=a,any_option=b,of=6))
        print(label,name,'first-option',f'{tot[0]}/{tot[2]}','any-option',f'{tot[1]}/{tot[2]}',dict(getattr(f,'stats',{})))
    return res
if __name__=='__main__':
    I='/work/p2/inputs/'
    codepaths=[a[0] for a in json.loads(gzip.open(I+'code.gz').read())]
    r=run('mixed-1M',I+'real.gz','prime1000000.json',briefs,paths)
    r+=run('repo-1M',I+'code.gz','codeprime1000000.json',reviews,codepaths)
    json.dump(r,open('/work/p2/eval/recall-dev.json','w'),indent=1)

def heldout():
    import re
    from heldout import HELDOUT_RETRIEVAL
    I='/work/p2/inputs/'
    out=[]
    for corp,gz,prime in (('mixed',I+'real.gz','prime1000000.json'),('repo',I+'code.gz','codeprime1000000.json')):
        c,src=corpus(gz,prime);body={p:s for p,_,s in src}
        for name,f in (('baseline',Finder(c)),('code-aware',CodeFinder(c,src))):
            r1=r3=0;n=0;sig=0
            for cc,path,q,rx in HELDOUT_RETRIEVAL:
                if cc!=corp:continue
                gold=next(i for i,l in enumerate(body[path].splitlines(),1) if re.search(rx,l))
                hits=f.search(path,q,3);n+=1
                cov=[h.start<=gold<h.start+len(h.lines) for h in hits]
                r1+=bool(cov[:1] and cov[0]);r3+=any(cov)
                out.append(dict(set=corp,finder=name,path=path,query=q,gold=gold,top1=bool(cov[:1] and cov[0]),top3=any(cov),starts=[h.start for h in hits]))
            print('heldout',corp,name,f'top1 {r1}/{n} top3 {r3}/{n}')
    return out
if __name__=='__main__':
    json.dump(heldout(),open('/work/p2/eval/recall-heldout.json','w'),indent=1)
