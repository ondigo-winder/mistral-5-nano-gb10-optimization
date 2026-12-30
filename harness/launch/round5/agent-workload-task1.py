# Round 5: SYNTHETIC agent-platform workload (coding-agent worker sessions), modelled on the token statistics of the
# 150 agent platform runs on the GB10 provider between 17 and 29 December 2026 (numbers only, no project content):
#   first prompt ~39K tokens (system prompt + tools + task, shared by every session), 42 turns per run (p90 101),
#   prompt per turn p50 150K / p90 331K / max 645K, growth per turn p50 1.4K / p90 13K, output per turn
#   (thinking + tool call) ~350 tokens median, p90 ~1.7K, p99 ~6K.
# Each session is a multi-turn loop: prompt(k) = prompt(k-1) + generated tokens + tool result + end-of-turn, so the
# whole history is a prefix-cache hit and only the new tokens are prefilled. Tool time is taken as zero (upper
# bound on load). Generation lengths are forced (ignore_eos) from a seeded sample, identical on every rank.
import json,gzip,random,hashlib,time,statistics
CTRL={1,2,3,4,34,35}
def enc(s):return [t for t in tok.encode(s,add_special_tokens=False) if t not in CTRL]
t0=time.monotonic();pool=[]
for f in ('/input/code.gz','/input/real.gz'):
 for path,kind,s in json.loads(gzip.open(f).read()):
  pool.extend(enc('\n\nFILE '+path+'\n'+s))
print('POOL',len(pool),round(time.monotonic()-t0,1),flush=True)
P=len(pool);cursor=[40000]
def take(n):
 a=cursor[0]%P;cursor[0]+=n
 return (pool+pool)[a:a+n] if a+n>P else pool[a:a+n]
SHARED=pool[:38000]
def qt(table,u):
 for (p0,v0),(p1,v1) in zip(table,table[1:]):
  if u<=p1:return int(v0+(v1-v0)*(u-p0)/(p1-p0))
 return table[-1][1]
OUT_Q=[(0,40),(.1,78),(.25,180),(.5,350),(.75,900),(.9,1740),(.97,3500),(1,4096)]
GROW_Q=[(0,60),(.1,199),(.25,600),(.5,1367),(.75,4000),(.9,13192),(.97,25000),(1,30000)]
rng=random.Random(2026)
class Sess:
 def __init__(s,i,ctx):
  s.i=i;s.ids=[1,3]+SHARED+take(max(0,ctx-38000-3))+[4];s.gen=[];s.k=0
S={}
REC=[];RES={}
def H(x):return hashlib.sha256(bytes(str(x),'ascii')).hexdigest()[:16]
def check_ranks(label,obj):
 h=H(obj);hs=[None]*4;T.distributed.all_gather_object(hs,h,group=G);assert len(set(hs))==1,(label,hs);return h
def drive(name,ids,turns,prime_only=False):
 """Run turns for the sessions in ids concurrently; a finished turn immediately submits the session's next turn."""
 st={};recs=[];tw=time.perf_counter()
 def submit(i):
  s=S[i];n=1 if prime_only else min(4096,qt(OUT_Q,rng.random()))
  lab=f'{name}-s{i}-t{s.k}'
  engine.add_request(lab,dict(prompt_token_ids=list(s.ids)),SamplingParams(temperature=0,max_tokens=n,ignore_eos=True))
  st[lab]=dict(i=i,add=time.perf_counter(),first=None,last=None,n=n,prompt=len(s.ids),cached=0,toks=None)
 for i in ids:submit(i)
 while engine.has_unfinished_requests():
  for part in engine.step():
   r=st.get(part.request_id)
   if r is None or not part.outputs:continue
   g=part.outputs[0];now=time.perf_counter()
   if g.token_ids and r['first'] is None:r['first']=now
   r['cached']=max(r['cached'],getattr(part,'num_cached_tokens',0) or 0)
   if part.finished:
    r['last']=now;r['toks']=list(g.token_ids);s=S[r['i']]
    gen=len(r['toks'])
    recs.append(dict(s=r['i'],turn=s.k,prompt=r['prompt'],cached=r['cached'],gen=gen,ttft=r['first']-r['add'],latency=now-r['add'],
                     tps=(gen-1)/(now-r['first']) if gen>1 and now>r['first'] else None))
    s.gen.append(H(r['toks']));s.k+=1
    if not prime_only:
     grow=qt(GROW_Q,rng.random());tool=max(50,grow-gen)
     s.ids=s.ids+r['toks']+[3]+take(tool)+[4]
     if s.k<turns:submit(r['i'])
 wall=time.perf_counter()-tw
 h=check_ranks(name,[S[i].gen for i in ids])
 return wall,recs,h
def q(xs,p):xs=sorted(x for x in xs if x is not None);return round(xs[min(len(xs)-1,int(p*len(xs)))],3) if xs else None
def scenario(name,new,ids,ctx,turns):
 for i in new:S[i]=Sess(i,ctx)
 pw=None
 if new:
  pw,_,_=drive(name+'-prime',new,1,prime_only=True)
  for i in new:S[i].k=0;S[i].gen=[]
 for i in ids:S[i].k=0
 wall,recs,h=drive(name,ids,turns)
 out=sum(r['gen'] for r in recs)
 lat=[r['latency'] for r in recs]
 summ=dict(sessions=len(ids),turns=turns,start_ctx=ctx,prime_s=pw,wall_s=wall,out_tokens=out,agg_out_tps=out/wall,
   turn_latency_p50=q(lat,.5),turn_latency_p90=q(lat,.9),ttft_p50=q([r['ttft'] for r in recs],.5),ttft_p90=q([r['ttft'] for r in recs],.9),
   tps_p50=q([r['tps'] for r in recs],.5),prompt_p50=q([r['prompt'] for r in recs],.5),prompt_max=max(r['prompt'] for r in recs),
   new_prefill_p50=q([r['prompt']-r['cached'] for r in recs],.5),turn_mean=statistics.mean(lat),projected_42_turns_s=statistics.mean(lat)*42,hash=h)
 RES[name]=summ;REC.extend(dict(r,scenario=name) for r in recs)
 print('ATLAS',name,json.dumps({k:(round(v,2) if isinstance(v,float) else v) for k,v in summ.items()}),flush=True)
assert engine.reset_prefix_cache()
scenario('S1-4x120K',[0,1,2,3],[0,1,2,3],120000,12)
scenario('S0-1x~150K',[],[0],0,6)
scenario('S2-8x120K',[4,5,6,7],[0,1,2,3,4,5,6,7],120000,8)
scenario('S3-4x350K',[8,9,10,11],[8,9,10,11],350000,8)
RES.update(rank=rank,engine_args=repr(globals().get('args','')),env={k:v for k,v in sorted(os.environ.items()) if k.startswith(('NCCL_','VLLM_'))})
(out/'agent.json').write_text(json.dumps(dict(summary=RES,turns=REC)))
print('ATLASDONE',flush=True)
