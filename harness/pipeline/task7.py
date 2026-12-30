# Context sweep: cold and warm prime, three short answers and a fixed decode measurement per size.
def load_sweep(n):
 rows=json.loads(gzip.open('/input/real.gz').read())
 order=[rows[i] for i in (4,5,2,3,0,1)]+rows[6:]
 total=0;selected=[]
 for path,kind,s in order:
  ids=tok.encode('\n\nSOURCE '+path+'\n'+s+'\n',add_special_tokens=False)
  if total+len(ids)<=n-64:selected.append((path,kind,s));total+=len(ids)
 session=GuardedSession(tok,selected,n-64)
 return session,total,[x[0] for x in selected]
set_opt(**ALL)
for n in (16384,65536,524288):
 sess,used,files=load_sweep(n)
 prebuild(sess,f'sweep{n}')
 assert engine.reset_prefix_cache()
 q=sess.doc.prepare(tok,'Acknowledge this document with OK.',4)
 cold=request(q,4,f'sweep-cold-{n}',True)
 warm=request(q,4,f'sweep-warm-{n}',True)
 dec=request(sess.doc.prepare(tok,'Describe the first source in detail.',256),256,f'sweep-decode-{n}',False)
 shorts=[]
 for i,(p,qq,gold) in enumerate(cases):
  if paths[p] not in files or gold=='UNKNOWN':continue
  tag=f'sweep-{n}-short-{i:02d}';pipe=Pipeline(sess,request,tag);rv=pipe.brief(paths[p],'In '+paths[p]+', '+qq)
  c=rv['citations'];shorts.append(dict(tag=tag,correct=rv['status']=='literal_match' and c[0]['value']==gold,seconds=pipe.metrics()['elapsed'],calls=len(pipe.calls)))
  if len(shorts)>=3:break
 rec=dict(rank=rank,n=n,used=used,files=len(files),fingerprint=sess.doc.fingerprint,
   cold={k:cold[k] for k in ('n','ttft','prefill_tps','cached','allocated','reserved','minAvailable','prompt_hash')},
   warm={k:warm[k] for k in ('n','ttft','cached','prompt_hash')},
   decode={k:dec[k] for k in ('n','generated','decode_tps','ttft','cached','allocated','reserved','minAvailable','prompt_hash')},shorts=shorts)
 (out/f'sweep-{n}.json').write_text(json.dumps(rec));print('SWEEP',n,cold['ttft'],warm['ttft'],dec['decode_tps'],flush=True)
