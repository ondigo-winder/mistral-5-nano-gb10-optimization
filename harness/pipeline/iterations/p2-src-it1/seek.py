"""Path-scoped, line-centred second search. No access to test labels."""
import re,math
from collections import defaultdict,Counter
from retrieval import terms, Passage

class Finder:
 def __init__(self,index):
  self.index=index
  self.files=defaultdict(dict)
  self.meta={}
  for h in index.items:
   self.files[h.path].update(enumerate(h.lines,h.start))
   self.meta[h.path]=(h.kind,h.digest)
  self.cache={}

 def search(self,path,q,k=3):
  lines=self.files[path]
  if path not in self.cache:
   words={i:terms(s) for i,s in lines.items()}
   self.cache[path]=(words,Counter(t for bag in words.values() for t in bag))
  words,freq=self.cache[path]
  query=terms(q.replace(path,''))
  weight={t:math.log(1+len(lines)/(1+freq[t])) for t in sorted(query)}
  phrases=re.findall(r'\b\d+(?:\.\d+)+\b|[A-Za-z_]\w*_\w+',q)
  ranks=[]
  for i,s in lines.items():
   if not words[i]&query:continue
   if s.strip().lower().startswith(q.lower()):score_bonus=50
   else:score_bonus=0
   near=set.union(*(words.get(j,set()) for j in range(i-2,i+3)))
   score=sum(v*((t in words[i])+.45*(t in near)) for t,v in weight.items())
   score+=sum(9 for t in phrases if re.search(r'(?<![\w.])'+re.escape(t)+r'(?!\w)',s,re.I))
   if re.match(r'\s*(?:async )?(?:class|def) ',s):score*=1.35
   ranks.append((-score-score_bonus,i))
  hits=[]
  for _,i in sorted(ranks):
   if any(x.start<=i<x.start+len(x.lines) for x in hits):continue
   a=b=i
   lead=8 if self.meta[path][0]=='tech' else 5
   for step in range(1,24):
    j=i-step if step<=lead else b+1
    if j not in lines:continue
    if sum(len(lines[u])+1 for u in range(min(a,j),max(b,j)+1))>1350:
     if j>b:break
     continue
    a,b=min(a,j),max(b,j)
   kind,digest=self.meta[path]
   hits.append(Passage(path,kind,a,tuple(lines[j] for j in range(a,b+1)),digest))
   if len(hits)>=k:break
  return hits

 def initial(self,queries,paths):
  result=[]
  for p,q in queries:
   path=paths[p]
   primary=[h for h in self.index.find(path+' '+q,12) if h.path==path]
   extra=self.search(path,q)
   exact=[h for h in extra if any(line.lower().strip().startswith(q.lower()) for line in h.lines)]
   for h in exact+primary+extra:
    if h not in result:
     result.append(h);break
  return result
