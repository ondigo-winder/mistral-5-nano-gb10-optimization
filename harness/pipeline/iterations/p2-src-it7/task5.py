# Held-out generalization on the warm repository corpus (cases written before any phase-2 run).
from heldout_cases import held_short,held_brief,held_anchors
set_opt(**ALL)
for i,(path,q,gold) in enumerate(held_short):
 tag=f'held-short-{i:02d}';q='In '+path+', '+q
 pipe=Pipeline(repo,request,tag);review=pipe.brief(path,q);cites=review['citations']
 correct=(review['status']=='literal_match' and cites[0]['value']==gold and cites[0]['path']==path) if gold!='UNKNOWN' else (review['status']=='abstain' and review['reason']==gold)
 save_record(tag,dict(tag=tag,q=q,expected=gold,path=path,review=review,correct=correct,**pipe.metrics()))
files=sorted({p for p,_ in held_brief[2]})
spec=(held_brief[0],held_brief[1],[(files.index(p),q) for p,q in held_brief[2]])
body={p:s for p,_,s in json.loads(gzip.open('/input/code.gz').read())}
def held_audit(r):
 tests=[]
 for path,rx,pattern in held_anchors:
  line=next(i for i,l in enumerate(body[path].splitlines(),1) if re.search(rx,l))
  ids=[i for i,h in enumerate(r['sources'],1) if h['path']==path and h['start']<=line<h['start']+len(h['lines'])]
  paras=[s for s in re.split(r'\n\s*\n',r['text']) if re.search(pattern,s,re.I)]
  tests.append(dict(file=path,line=line,pattern=pattern,retrieved=bool(ids),mentioned=bool(paras),linked=any(f'[S{i}]' in s for s in paras for i in ids)))
 return tests
for label,opts in (('p2',ALL),('p1',{})):
 set_opt(**opts)
 tag=f'held-long-{label}-encoder'
 r=Pipeline(repo,request,tag).report(spec,files)
 r['anchors']=held_audit(r);save_record(tag,r)
