# Round-4 engine microbenchmark at the warm 1M mixed prefix (same prompts for every engine variant).
exec(compile(Path('/input/task_p2_common.py').read_text(),'/input/task_p2_common.py','exec'),globals())
import topics
assert topics.PARALLEL is not None
MB={}
def H(s):return hashlib.sha256(s.encode()).hexdigest()[:16]
def Q(text,limit):return large.doc.prepare(tok,text,limit)
def batch(jobs,label):
 t0=time.perf_counter();rs=topics.PARALLEL(jobs);wall=time.perf_counter()-t0
 rec=dict(wall=wall,n=len(rs),generated=[r['generated'] for r in rs],done=[r['times'][-1] for r in rs],ttft=[r['ttft'] for r in rs],
          tps=[r['decode_tps'] for r in rs],hash=[H(r['text']) for r in rs],labels=[r['tag'] for r in rs])
 rec['agg_tps']=sum(rec['generated'])/wall
 print('MB',label,round(wall,2),round(rec['agg_tps'],1),flush=True)
 return rec
# 1) single stream, forced 256 tokens, twice (decode latency; run-to-run determinism)
for k in (1,2):
 r=request(Q('Write a detailed commentary on the contracts pretzel.txt and array.txt, clause by clause.',256),256,f'mb-b1-{k}',False)
 MB[f'b1_{k}']=dict(tps=r['decode_tps'],ttft=r['ttft'],generated=r['generated'],seconds=r['times'][-1],hash=H(r['text']))
 print('MB b1',k,r['decode_tps'],flush=True)
# 2) eight streams, forced 256 tokens each, twice
topics8=['term and renewal','audit rights','governing law','assignment','termination','payments and royalties','confidentiality','notices']
for k in (1,2):
 MB[f'b8_{k}']=batch([(Q(f'Write a detailed commentary on {t} in pretzel.txt and array.txt.',256),256,f'mb-b8-{k}-{i}',False) for i,t in enumerate(topics8)],f'b8_{k}')
# 3) claim-check storm: 48 requests, each a distinct ~300-token passage plus a statement, 16 forced tokens
rows=json.loads(gzip.open('/input/real.gz').read())
chunks=[]
for path,kind,s in rows:
 for j in range(0,min(len(s),6000),1200):
  if len(chunks)<48 and len(s[j:j+1200])>600:chunks.append((path,s[j:j+1200]))
assert len(chunks)==48
def judge(i,path,c):return (Q('Check one statement against only the supplied passage. Output only JSON with keys verdict and lines.\nPassage data ('+path+'):\n'+c+'\nStatement data: the passage states an obligation.',16),16,f'mb-judge-{i}',False)
MB['judges']=batch([judge(i,p,c) for i,(p,c) in enumerate(chunks)],'judges')
# 4) mixed, generations first: 4 forced 384-token generations, then 40 claim checks (pipeline order)
gens=[(Q(f'Write a detailed commentary on {t} in pretzel.txt and array.txt.',384),384,f'mb-mixgen-{i}',False) for i,t in enumerate(topics8[:4])]
MB['mixed_gen_first']=batch(gens+[judge(i,p,c) for i,(p,c) in enumerate(chunks[:40])],'mixed_gen_first')
# 5) mixed, checks first: the same 40 checks queued before the 4 generations (follow-ups arriving behind queued checks)
MB['mixed_judge_first']=batch([judge(i,p,c) for i,(p,c) in enumerate(chunks[8:48])]+[(Q(f'Write a detailed commentary on {t} in pretzel.txt and array.txt.',384),384,f'mb-mixgen2-{i}',False) for i,t in enumerate(topics8[4:])],'mixed_judge_first')
for key in ('mixed_gen_first','mixed_judge_first'):
 m=MB[key];g=[d for d,l in zip(m['done'],m['labels']) if 'mixgen' in l];j=[d for d,l in zip(m['done'],m['labels']) if 'judge' in l]
 m['gen_done_max']=max(g);m['judge_done_max']=max(j)
MB.update(rank=rank,engine_args=repr(globals().get('args','')),env={k:v for k,v in sorted(os.environ.items()) if k.startswith(('NCCL_','VLLM_'))})
(out/'microbench.json').write_text(json.dumps(MB))
print('MICROBENCH',json.dumps({k:(round(v['tps'],1) if k.startswith('b1') else round(v['wall'],2)) for k,v in MB.items() if isinstance(v,dict) and ('wall' in v or 'tps' in v)}),flush=True)
