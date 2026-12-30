# Exact capacity check on the warm 1M mixed prefix: prompt + reserved generation = 1,048,576 tokens.
from stable import WINDOW
tail=list(tok.encode('\nQUESTION\nWrite a very long, detailed commentary on every source in the document, source by source, without stopping.',add_special_tokens=False))+[4,34,35]
space=tok.encode(' ',add_special_tokens=False)
ids=list(large.doc.prefix)
ids=ids+space*(WINDOW-32768-len(ids)-len(tail))+tail
assert len(ids)+32768==WINDOW==1048576
r=request(ids,32768,'capacity-forced',False)
gen=r['raw']
pos=gen.find('</s>')
r['first_eos_char']=pos
# Approximate token index of the first natural EOS inside the forced generation (re-encoding the decoded prefix).
r['first_eos_token_approx']=len(tok.encode(gen[:pos],add_special_tokens=False))+1 if pos>=0 else None
r['total_tokens']=len(ids)+r['generated']
r.pop('raw');r['text']=r['text'][:2000]
r.update(rank=rank);(out/'capacity-forced.json').write_text(json.dumps(r))
print('CAPACITY',len(ids),r['generated'],r['total_tokens'],r['finish'],flush=True)
# Natural (useful) output: same window budget, stop at EOS.
q=large.doc.prepare(tok,'Write a detailed review of the two contracts in the document (pretzel.txt and array.txt): term, renewal, audit, governing law and assignment. Use as many words as needed.',32768)
r=request(q,32768,'natural-output',True)
r.update(rank=rank,repetition=repetition([x for x in r['text'].split('\n') if x.strip()]),words=len(r['text'].split()))
r.pop('raw');(out/'natural-output.json').write_text(json.dumps(r))
print('NATURAL',r['generated'],r['finish'],flush=True)
