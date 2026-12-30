def load_code(n):
 rows=json.loads(gzip.open('/input/code.gz').read())
 rng=random.Random(67)
 total=0;selected=[]
 for path,kind,s in rows:
  ids=tok.encode('\n\nSOURCE '+path+'\n'+s+'\n',add_special_tokens=False)
  if total+len(ids)<=n:
   selected.append((path,kind,s));total+=len(ids)
  if n-total<200:break
 rng.shuffle(selected)
 print('SELECT',n,total,len(selected),flush=True)
 assert all(p in [x[0] for x in selected] for p,_,_ in rows[:18])
 assert total>n*.98
 session=GuardedSession(tok,selected,n)
 assert engine.reset_prefix_cache()
 r=request(session.doc.prepare(tok,'Acknowledge this document with OK.',4),4,'codeprime'+str(n),True)
 r.update(rank=rank,used=total,paths=[x[0] for x in selected],fingerprint=session.doc.fingerprint)
 (out/f'codeprime{n}.json').write_text(json.dumps(r))
 print('PRIMED',n,r['ttft'],flush=True)
 return session
repo=load_code(1000000)
codepaths=[a[0] for a in json.loads(gzip.open('/input/code.gz').read())]
set_opt(**ALL)
prebuild(repo,'repo1M')
evaluate(repo,1000000,reviews,codepaths,False)
tag='deep-1000000-django'
save_record(tag,Pipeline(repo,request,tag).report(reviews[1],codepaths,2200,2800,6))
