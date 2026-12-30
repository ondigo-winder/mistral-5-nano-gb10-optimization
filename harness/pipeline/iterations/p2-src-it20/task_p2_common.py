# Phase 2 shared helpers (exec'd in engine globals after task0). Rank-deterministic.
import json,gzip,re,time,hashlib,statistics
import topics
from topics import Pipeline
from cases import paths, cases, briefs, reviews
from audit import audit
from dedup import repetition
P2_PROFILE=Path('/input/profile.txt').read_text().strip() if Path('/input/profile.txt').exists() else os.environ.get('P2_PROFILE','?')
def save_record(tag,record):
 record.update(rank=rank)
 (out/(tag+'.json')).write_text(json.dumps(record))
 print('CHECKED',tag,record.get('status'),record.get('words'),flush=True)
def set_opt(**kw):
 topics.OPT.update(adaptive=False,code=False,recover=False,dedup=False);topics.OPT.update(kw)
 print('OPT',dict(topics.OPT),flush=True)
ALL=dict(adaptive=True,code=True,recover=True,dedup=True)
def evaluate(session,n,specs,files,shorts=True,prefix=''):
 if shorts:
  for i,(p,q,gold) in enumerate(cases):
   tag=f'{prefix}short-{n}-{i:02d}'
   q='In '+paths[p]+', '+q
   pipe=Pipeline(session,request,tag)
   review=pipe.brief(paths[p],q)
   cites=review['citations']
   correct=(review['status']=='literal_match' and cites[0]['value']==gold and cites[0]['path']==paths[p]) if gold!='UNKNOWN' else (review['status']=='abstain' and review['reason']==gold)
   save_record(tag,dict(tag=tag,q=q,expected=gold,path=paths[p],review=review,correct=correct,**pipe.metrics()))
 for spec in specs:
  tag=f'{prefix}long-{n}-{spec[0]}'
  report=Pipeline(session,request,tag).report(spec,files)
  report['anchors']=audit(report)
  save_record(tag,report)
def prebuild(session,label):
 # Build the code index once per session, outside the timed analyses; time recorded separately.
 if not topics.OPT['code'] or getattr(session,'_codefinder',None) is not None:return
 from codeseek import CodeFinder
 t=time.monotonic();session._codefinder=CodeFinder(session.index)
 rec=dict(rank=rank,label=label,seconds=time.monotonic()-t,files=len(session._codefinder.code.files),
   modes={m:sum(f.mode==m for f in session._codefinder.code.files.values()) for m in ('python','c','lexical')})
 (out/f'codeindex-{label}.json').write_text(json.dumps(rec));print('CODEINDEX',rec,flush=True)
if Path('/input/par.on').exists() and getattr(topics,'PARALLEL',None) is None:
 exec(compile(Path('/input/par.py').read_text(),'/input/par.py','exec'),globals())
