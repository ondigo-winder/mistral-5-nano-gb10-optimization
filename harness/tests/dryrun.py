"""SYNTHETIC end-to-end dry run of the phase-2 task chain with a fake tokenizer, engine and model.
Checks task wiring only; no timing or quality meaning."""
import os,sys,json,re,time,hashlib,shutil,gzip,random,traceback
# Developer dry run: paths below are those of the build workspace; adjust SRC and the input paths to rerun.
from pathlib import Path
SRC='/work/p2/src20'
sys.path.insert(0,'/tmp/t20');sys.path.insert(0,SRC)
from fakes import FakeModel
os.environ['RANK']='0';os.environ['P2_PROFILE']=sys.argv[1] if len(sys.argv)>1 else 'speed'
class Tok:
    table={};rev=[]
    def encode(self,s,add_special_tokens=False):
        out=[]
        for i in range(0,len(s),4):
            c=s[i:i+4]
            if c not in self.table:self.table[c]=100+len(self.rev);self.rev.append(c)
            out.append(self.table[c])
        return out
    def apply_chat_template(self,msgs,add_generation_prompt=True,reasoning_effort='low'):return [1]+self.encode(msgs[0]['content'])+[4]
    def decode(self,ids,skip_special_tokens=False):
        m={1:'<s>',2:'</s>',3:'[INST]',4:'[/INST]',34:'[THINK]',35:'[/THINK]'}
        return ''.join(m[i] if i in m else self.rev[i-100] for i in ids)
class Engine:
    def reset_prefix_cache(self):return True
tok=Tok();engine=Engine();model=FakeModel()
inp=Path('/work/p2/dryrun/input');out=Path('/work/p2/dryrun/out')
shutil.rmtree(inp,ignore_errors=True);shutil.rmtree(out,ignore_errors=True);inp.mkdir();out.mkdir()
for f in os.listdir(SRC):
    if f.endswith('.py'):shutil.copy(os.path.join(SRC,f),inp)
for f in ('real.gz','code.gz'):shutil.copy('/work/p2/inputs/'+f,inp)
def request(ids,count,label,stop=False):
    text=tok.decode(ids)
    q=text.rsplit('\nQUESTION\n',1)[-1].replace('[/INST][THINK][/THINK]','')
    if len(ids)+count>1048576:raise ValueError('over window')
    r=model(['Q',q],count,label,stop)
    if not stop:
        r['text']=(r['text']+' filler')*1;r['generated']=count;r['finish']='length'
    r.update(prefill_tps=1.0,prefill_seconds=0.1,steps=1,minAvailable=1,tag=label,counts=[1],allocated=1,reserved=1,
             prompt_hash=hashlib.sha256(bytes(str(ids),'ascii')).hexdigest(),n=len(ids))
    return r
g=dict(globals())
sys.path.insert(0,str(inp))
src=(inp/'task0.py').read_text()
src=src.replace('from vllm.distributed.parallel_state import get_world_group\nG=get_world_group().cpu_group\n','').replace('T=torch\n','')
src=src[:src.index('def request')]+src[src.index('def load_real'):]
src=src.replace("'/input/","'"+str(inp)+"/")
os.chdir(inp)
import topics
if os.environ.get('PAR')=='1':topics.PARALLEL=lambda jobs:[dict(request(*j),batch=len(jobs)) for j in jobs]
def _stream(jobs,follow):
    jobs=list(jobs);out=[];k=0
    while k<len(jobs):
        r=dict(request(*jobs[k]),batch=1,stream=True);out.append(r);jobs+=follow(k,r) or [];k+=1
    return out
if os.environ.get('PAR')=='1':topics.STREAM=_stream
t=time.time()
for n in range(10):
    s=src if n==0 else (inp/f'task{n}.py').read_text().replace("'/input/","'"+str(inp)+"/").replace("Path('/input/","Path('"+str(inp)+"/")
    try:
        exec(compile(s,f'task{n}','exec'),g);print('DONE',n,round(time.time()-t,1),flush=True)
    except Exception:
        traceback.print_exc();print('FAIL',n,flush=True)
print(sorted(os.listdir(out)))
