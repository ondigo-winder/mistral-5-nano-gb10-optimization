# Cache-state check (added during the precision run, before the engine reached task 9):
# the same 21 short questions on a freshly re-primed 1M mixed prefix, asked three times:
# pass A cold question tails (phase-2 pipeline), pass B warm (phase-2), pass C warm (all switches off = phase-1 pipeline).
assert engine.reset_prefix_cache()
r=request(large.doc.prepare(tok,'Acknowledge this document with OK.',4),4,'reprime1000000',True)
r.update(rank=rank,fingerprint=large.doc.fingerprint);(out/'reprime1000000.json').write_text(json.dumps(r))
print('REPRIMED',r['ttft'],flush=True)
for label,opts in (('cacheA',ALL),('cacheB',ALL),('cacheC',{})):
 set_opt(**opts)
 evaluate(large,1000000,[],paths,True,prefix=label+'-')
