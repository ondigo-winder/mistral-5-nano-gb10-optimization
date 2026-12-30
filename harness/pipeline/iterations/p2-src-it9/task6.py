# Ablations on the warm repository corpus: phase-1 replica (all off) and leave-one-out variants.
variants=[('off',{})]+[(f'no-{k}',{**ALL,k:False}) for k in ('adaptive','code','recover','dedup')]
cases_ab=[('cpython',reviews[0],850,1100,3),('django',reviews[1],850,1100,3)]
if P2_PROFILE=='speed':cases_ab.append(('deep',reviews[1],2200,2800,6))
for name,opts in variants:
 for label,spec,lo,hi,parts in cases_ab:
  if name!='off' and label=='deep' and name not in ('no-recover','no-dedup'):continue
  set_opt(**opts)
  tag=f'ab-{name}-{label}'
  r=Pipeline(repo,request,tag).report(spec,codepaths,lo,hi,parts)
  r['anchors']=audit(dict(r,tag='x-'+('django' if label=='deep' else label)))
  save_record(tag,r)
