# Last task: one token over the window must be refused. Rebuilt on the 1M mixed session.
from stable import WINDOW
tail=list(tok.encode('\nQUESTION\nOK?',add_special_tokens=False))+[4,34,35]
space=tok.encode(' ',add_special_tokens=False)
ids=list(large.doc.prefix)+tail
# One token over the window must be refused before generation.
try:
 over=request(ids+space*(WINDOW+1-len(ids)),1,'capacity-over',False);status='accepted'
except Exception as ex:
 status='rejected: '+type(ex).__name__+': '+str(ex)[:200]
(out/'capacity-over.json').write_text(json.dumps(dict(rank=rank,prompt=WINDOW+1,max_tokens=1,status=status)))
print('OVER',status,flush=True)
