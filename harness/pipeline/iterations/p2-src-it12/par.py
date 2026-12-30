# Batched requests for the TP4 engine (exec'd in engine globals after task0). Requires max_num_seqs > 1.
# All ranks submit the same jobs in the same order; the combined prompt hash is checked across ranks.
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
  engine.add_request(lab,dict(prompt_token_ids=ids),SamplingParams(temperature=0,max_tokens=count,ignore_eos=not stop))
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
import topics as _topics
_topics.PARALLEL=request_many
print('PARALLEL enabled',flush=True)
