# Batched requests for the TP4 engine (exec'd in engine globals after task0). Requires max_num_seqs > 1.
# All ranks submit the same jobs in the same order; the combined prompt hash is checked across ranks.
def _prio(label):
 # With scheduling_policy='priority' (engine variant), claim checks yield to generations (lower value runs first).
 sc=getattr(getattr(engine,'vllm_config',None),'scheduler_config',None)
 if getattr(sc,'policy','fcfs')!='priority':return {}
 return dict(priority=1 if 'judge' in label else 0)
def request_many(jobs):
 hs=[hashlib.sha256(bytes(str(ids),'ascii')).hexdigest() for ids,_,_,_ in jobs]
 h=hashlib.sha256(''.join(hs).encode()).hexdigest()
 hashes=[None]*4
 T.distributed.all_gather_object(hashes,h,group=G)
 assert len(set(hashes))==1
 T.distributed.barrier(group=G)
 tick=time.perf_counter()
 st={}
 for k,(ids,count,label,stop) in enumerate(jobs):
  lab=f'{label}#{k}'
  engine.add_request(lab,dict(prompt_token_ids=ids),SamplingParams(temperature=0,max_tokens=count,ignore_eos=not stop),**_prio(label))
  st[lab]=dict(k=k,stamps=[],last=0,counts=[],cached=-1,gen=None)
 while engine.has_unfinished_requests():
  for part in engine.step():
   s=st.get(part.request_id)
   if s is None or not part.outputs:continue
   g=part.outputs[0];s['gen']=g
   s['cached']=max(s['cached'],getattr(part,'num_cached_tokens',-1) or 0)
   if len(g.token_ids)>s['last']:
    s['stamps'].append(time.perf_counter()-tick);s['last']=len(g.token_ids);s['counts'].append(s['last'])
 out=[None]*len(jobs)
 for lab,s in st.items():
  ids,count,label,stop=jobs[s['k']];g=s['gen'];stamps=s['stamps']
  assert g is not None and stamps
  out[s['k']]=dict(finish=g.finish_reason,cached=s['cached'],n=len(ids),prompt_hash=hs[s['k']],ttft=stamps[0],generated=s['last'],times=stamps,
   decode_tps=(s['last']-s['counts'][0])/(stamps[-1]-stamps[0]) if len(stamps)>1 else None,text=g.text,
   raw=tok.decode(list(g.token_ids),skip_special_tokens=False),tag=label,batch=len(jobs))
 return out
def request_stream(jobs,follow):
 """Like request_many, but follow(k,result) may return further jobs when job k finishes; they join the running
 batch at once (same engine step on every rank, since all ranks see the same finished outputs). The hash of every
 submitted job is compared across ranks at the start and again at the end."""
 jobs=list(jobs)
 hx=lambda ids:hashlib.sha256(bytes(str(ids),'ascii')).hexdigest()
 hs=[hx(j[0]) for j in jobs]
 hashes=[None]*4
 T.distributed.all_gather_object(hashes,hashlib.sha256(''.join(hs).encode()).hexdigest(),group=G)
 assert len(set(hashes))==1
 T.distributed.barrier(group=G)
 base=len(jobs)
 st={};out={}
 def add(k):
  ids,count,label,stop=jobs[k];lab=f'{label}#{k}'
  engine.add_request(lab,dict(prompt_token_ids=ids),SamplingParams(temperature=0,max_tokens=count,ignore_eos=not stop),**_prio(label))
  st[lab]=dict(k=k,stamps=[],last=0,counts=[],cached=-1,gen=None,t0=time.perf_counter())
 for k in range(len(jobs)):add(k)
 while engine.has_unfinished_requests():
  for part in engine.step():
   s=st.get(part.request_id)
   if s is None or not part.outputs:continue
   g=part.outputs[0];s['gen']=g
   s['cached']=max(s['cached'],getattr(part,'num_cached_tokens',-1) or 0)
   if len(g.token_ids)>s['last']:
    s['stamps'].append(time.perf_counter()-s['t0']);s['last']=len(g.token_ids);s['counts'].append(s['last'])
   if part.finished and s['k'] not in out:
    k=s['k'];ids,count,label,stop=jobs[k];stamps=s['stamps']
    assert stamps
    out[k]=dict(finish=g.finish_reason,cached=s['cached'],n=len(ids),prompt_hash=hs[k],ttft=stamps[0],generated=s['last'],times=stamps,
     decode_tps=(s['last']-s['counts'][0])/(stamps[-1]-stamps[0]) if len(stamps)>1 else None,text=g.text,
     raw=tok.decode(list(g.token_ids),skip_special_tokens=False),tag=label,batch=base,stream=True)
    for j in follow(k,out[k]) or []:
     jobs.append(j);hs.append(hx(j[0]));add(len(jobs)-1)
 assert len(out)==len(jobs)
 hashes=[None]*4
 T.distributed.all_gather_object(hashes,hashlib.sha256(''.join(hs).encode()).hexdigest(),group=G)
 assert len(set(hashes))==1
 return [out[k] for k in range(len(jobs))]
import topics as _topics
_topics.PARALLEL=request_many
_topics.STREAM=request_stream
print('PARALLEL enabled (streaming follow-ups)',flush=True)
