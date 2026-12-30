# Round 6: reasoning-effort A/B for quality (low / high / max) on 404 graded tasks:
# 60 bug-fix tasks in real library code (CPython/Django functions with one injected single-token bug), HumanEval (164),
# MBPP sanitized (first 100) and 80 output-prediction tasks on HumanEval reference solutions. Same prompts and seeds for
# every effort; sampling as the production server applies to coding-agent requests (temperature 1.0, top_p 1.0).
# Grading happens offline (code execution in an isolated sandbox, never on the GB10s).
import json,hashlib,time
from tasks_ab import TASKS
CAP={'low':8192,'high':16384,'max':24576}
def H(x):return hashlib.sha256(bytes(str(x),'ascii')).hexdigest()[:16]
SUM={}
for effort in ('low','high','max'):
 t0=time.perf_counter();st={};res={}
 for k,t in enumerate(TASKS):
  ids=tok.apply_chat_template([dict(role='user',content=t['prompt'])],add_generation_prompt=True,reasoning_effort=effort)
  lab=f'ab-{effort}-{k}'
  engine.add_request(lab,dict(prompt_token_ids=list(ids)),SamplingParams(temperature=1.0,top_p=1.0,max_tokens=CAP[effort],seed=1000+k))
  st[lab]=dict(k=k,add=time.perf_counter(),first=None,n=len(ids))
 while engine.has_unfinished_requests():
  for part in engine.step():
   r=st.get(part.request_id)
   if r is None or not part.outputs:continue
   g=part.outputs[0]
   if r['first'] is None and g.token_ids:r['first']=time.perf_counter()
   if not part.finished:continue
   now=time.perf_counter();ids=list(g.token_ids)
   raw=tok.decode(ids,skip_special_tokens=False).replace('</s>','')
   if '[/THINK]' in raw:think,ans=raw.rsplit('[/THINK]',1)
   elif '[THINK]' in raw:think,ans=raw,''
   else:think,ans='',raw
   t=TASKS[r['k']]
   res[r['k']]=dict(id=t['id'],set=t['set'],prompt_tokens=r['n'],gen=len(ids),finish=g.finish_reason,seconds=now-r['add'],
     decode_s=now-(r['first'] or now),think_chars=len(think),answer=ans[-8000:],hash=H(ids))
   if len(res)%50==0:print('AB',effort,len(res),round(now-t0,1),flush=True)
 wall=time.perf_counter()-t0
 order=[res[k] for k in range(len(TASKS))]
 hs=[None]*4;T.distributed.all_gather_object(hs,H([x['hash'] for x in order]),group=G);assert len(set(hs))==1,hs
 gen=[x['gen'] for x in order]
 SUM[effort]=dict(wall_s=wall,gen_total=sum(gen),gen_mean=sum(gen)/len(gen),truncated=sum(x['finish']=='length' for x in order),hash=hs[0])
 (out/f'ab-{effort}.json').write_text(json.dumps(dict(summary=SUM[effort],results=order)))
 print('ABDONE',effort,json.dumps(SUM[effort]),flush=True)
(out/'ab-summary.json').write_text(json.dumps(dict(SUM,rank=rank,engine_args=repr(globals().get('args','')))))
