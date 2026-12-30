from cases import paths, cases, briefs, reviews
from topics import Pipeline
from audit import audit
def save_record(tag,record):
 record.update(rank=rank)
 (out/(tag+'.json')).write_text(json.dumps(record))
 print('CHECKED',tag,record.get('status'),record.get('words'),flush=True)
def evaluate(session,n,specs,files,shorts=True):
 if shorts:
  for i,(p,q,gold) in enumerate(cases):
   tag=f'short-{n}-{i:02d}'
   q='In '+paths[p]+', '+q
   pipe=Pipeline(session,request,tag)
   review=pipe.brief(paths[p],q)
   cites=review['citations']
   correct=(review['status']=='literal_match' and cites[0]['value']==gold and cites[0]['path']==paths[p]) if gold!='UNKNOWN' else (review['status']=='abstain' and review['reason']==gold)
   save_record(tag,dict(tag=tag,q=q,expected=gold,path=paths[p],review=review,correct=correct,**pipe.metrics()))
 for spec in specs:
  tag=f'long-{n}-{spec[0]}'
  report=Pipeline(session,request,tag).report(spec,files)
  report['anchors']=audit(report)
  save_record(tag,report)
evaluate(large,1000000,briefs,paths)
