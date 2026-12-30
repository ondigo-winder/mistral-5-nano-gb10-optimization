# Perf workload A: decode at 262K context, warm prefix. Forced length (comparable tokens) and natural stop.
exec(compile(Path('/input/task_p2_common.py').read_text(),'/input/task_p2_common.py','exec'),globals())
q=small.doc.prepare(tok,'Write a detailed commentary on the contracts pretzel.txt and array.txt, clause by clause.',1024)
r=request(q,1024,'decode-forced',False);r.update(rank=rank);r.pop('raw');(out/'decode-forced.json').write_text(json.dumps(r))
print('DECODE',r['decode_tps'],r['ttft'],flush=True)
q=small.doc.prepare(tok,'Write a detailed review of the two contracts in the document (pretzel.txt and array.txt): term, renewal, audit, governing law and assignment.',4096)
r=request(q,4096,'decode-natural',True);r.update(rank=rank);r.pop('raw');(out/'decode-natural.json').write_text(json.dumps(r))
print('NATURAL',r['decode_tps'],r['generated'],r['finish'],flush=True)
