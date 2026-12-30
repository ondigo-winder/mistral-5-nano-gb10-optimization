import re,random,hashlib,statistics,math
from vllm.distributed.parallel_state import get_world_group
G=get_world_group().cpu_group
from stable import Document
from scoped import GuardedSession
import gzip,random
T=torch
rank=int(os.environ['RANK'])
def request(ids,count,label,stop=False):

 torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats()
 params=SamplingParams(temperature=0,max_tokens=count,ignore_eos=not stop)
 stamps=[];last=0;counts=[];cached=-1
 h=hashlib.sha256(bytes(str(ids),'ascii')).hexdigest()
 hashes=[None]*4
 T.distributed.all_gather_object(hashes,h,group=G)
 assert len(set(hashes))==1
 T.distributed.barrier(group=G)
 tick=time.perf_counter()
 engine.add_request(label,dict(prompt_token_ids=ids),params)
 tpre=time.perf_counter();steps=0;avail=[]
 while engine.has_unfinished_requests():
  res=engine.step()
  if not stamps:
   steps+=1
   avail.append(int(re.search(r"MemAvailable:\s+(\d+)",Path("/proc/meminfo").read_text()).group(1))*1024)
   if steps%8==0:print("PROGRESS",label,steps,round(time.perf_counter()-tick,2),flush=True)
  for part in res:
   if not part.outputs:continue
   gen=part.outputs[0]
   cached=max(cached,getattr(part,'num_cached_tokens',-1) or 0)
   if len(gen.token_ids)>last:
    stamps.append(time.perf_counter()-tick);last=len(gen.token_ids);counts.append(last)
 assert stamps and not engine.has_unfinished_requests()
 return dict(finish=gen.finish_reason,cached=cached,counts=counts,prefill_tps=len(ids)/(stamps[0]-(tpre-tick)),prefill_seconds=stamps[0]-(tpre-tick),steps=steps,minAvailable=min(avail),tag=label,n=len(ids),prompt_hash=hashlib.sha256(bytes(str(ids),'ascii')).hexdigest(),ttft=stamps[0],effective_prefill=len(ids)/stamps[0],decode_tps=(last-counts[0])/(stamps[-1]-stamps[0]) if len(stamps)>1 else None,generated=last,times=stamps,text=gen.text,raw=tok.decode(list(gen.token_ids),skip_special_tokens=False),allocated=T.cuda.max_memory_allocated(),reserved=T.cuda.max_memory_reserved())




def load_real(n):
 rows=json.loads(gzip.open('/input/real.gz').read())
 rng=random.Random(67)
 rows=rows[:10]+rows[10:13]+rows[15:65]+[rows[13]]+rows[65:]+[rows[14]]
 total=0;selected=[]
 for path,kind,s in rows:
  ids=tok.encode('\n\nSOURCE '+path+'\n'+s+'\n',add_special_tokens=False)
  if total+len(ids)<=n:
   selected.append((path,kind,s));total+=len(ids)
  if n-total<200:break
 rng.shuffle(selected)
 print('SELECT',n,total,len(selected),flush=True)
 assert all(p in [x[0] for x in selected] for p,_,_ in rows[:10])
 assert total>n*.98
 session=GuardedSession(tok,selected,n)
 assert engine.reset_prefix_cache()
 r=request(session.doc.prepare(tok,'Acknowledge this document with OK.',4),4,'prime'+str(n),True)
 r.update(rank=rank,used=total,paths=[x[0] for x in selected],fingerprint=session.doc.fingerprint)
 (out/f'prime{n}.json').write_text(json.dumps(r))
 print('PRIMED',n,r['ttft'],flush=True)
 return session
print('TASK0 ready (no document prime)',flush=True)
