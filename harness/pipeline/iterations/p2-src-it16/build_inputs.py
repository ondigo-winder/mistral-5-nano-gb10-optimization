import sys,os,hashlib,json,pathlib
P=pathlib.Path
import urllib.request as u,zipfile,io,re
w=P('work/real');w.mkdir(exist_ok=True)
urls={'cuad.zip':'https://raw.githubusercontent.com/TheAtticusProject/cuad/main/data.zip','django.zip':'https://codeload.github.com/django/django/zip/refs/tags/5.1.4','python.zip':'https://codeload.github.com/python/cpython/zip/refs/tags/v3.12.8','alice.txt':'https://www.gutenberg.org/cache/epub/11/pg11.txt','federalist.txt':'https://www.gutenberg.org/cache/epub/1404/pg1404.txt',**{f'rfc{i}.txt':f'https://www.rfc-editor.org/rfc/rfc{i}.txt' for i in [9110,9111,9112,8259,9000]}}
def contracts():
 z=zipfile.ZipFile(w/'cuad.zip')
 return json.loads(z.read('CUADv1.json'))['data']
manifest=json.loads((P(__file__).resolve().parents[1]/'sources.json').read_text())
for k,url in urls.items():
 if not (w/k).exists():(w/k).write_bytes(u.urlopen(url,timeout=120).read())
 if hashlib.sha256((w/k).read_bytes()).hexdigest()!=manifest[k]['sha256']:raise ValueError('Different source bytes: '+k)
import gzip,random,textwrap
ds=contracts()
rows=[]
def add(name,kind,s):
 s=s.replace('\r\n','\n').replace('\r','\n')
 if kind=='contract':s=re.sub('[ \t]+',' ',s)
 s='\n'.join(line if len(line)<500 else '\n'.join(textwrap.wrap(line,180,break_on_hyphens=False)) for line in s.splitlines())
 rows.append([name,kind,s])
for i,name in [(162,'pretzel'),(254,'array')]:add(name+'.txt','contract',ds[i]['paragraphs'][0]['context'])
for name in ['alice','rfc8259']:add(name+'.txt','general' if name=='alice' else 'tech',(w/(name+'.txt')).read_text(encoding='utf-8-sig'))
keys=['Lib/functools.py','Lib/concurrent/futures/thread.py','django/core/cache/backends/locmem.py','django/core/cache/backends/base.py','django/db/transaction.py','Lib/concurrent/futures/_base.py']
pool=[]
for k in ['python.zip','django.zip']:
 z=zipfile.ZipFile(w/k)
 for name in z.namelist():
  if not name.endswith('.py'):continue
  path=name.split('/',1)[1]
  if not path.startswith(('Lib/','django/')):continue
  if path in keys:add(path,'code',z.read(name).decode())
  elif 800<z.getinfo(name).file_size<90000:
   try:pool.append((path,z.read(name).decode()))
   except UnicodeError:pass
assert len(rows)==10,len(rows)
for name in ['rfc9111','rfc9112','rfc9110','federalist','rfc9000']:add(name+'.txt','general' if name=='federalist' else 'tech',(w/(name+'.txt')).read_text(encoding='utf-8-sig'))
random.Random(89).shuffle(pool)
for path,s in pool:
 add(path,'code',s)
 if sum(len(a[2]) for a in rows)>6500000:break
b=json.dumps(rows,ensure_ascii=True).encode()
(w/'real.gz').write_bytes(gzip.compress(b,mtime=0))
print(len(rows),len(b),[(a,len(c)) for a,b,c in rows[:15]])

import gzip,random,math,textwrap,collections
sys.path.insert(0,str(w))
from retrieval import terms
search=['JSONDecoder raw_decode scan_once JSONDecodeError strict parse_constant','PyScanner scanner scan_once_unicode parse_constant NaN Infinity','test_decode raw_decode test_fail JSONDecodeError extra data','json.loads allow_nan parse_constant strict RFC','transaction atomic savepoint_ids needs_rollback durable _from_testcase','on_commit run_on_commit savepoint_rollback robust in_atomic_block','test_robust on_commit savepoint_rollback TestCase captureOnCommitCallbacks','transactions savepoint robust rollback callbacks autocommit']
names=[];features=[];bodies=[];counts=collections.Counter()
words=set.union(*(terms(q) for q in search))
for k in ('python.zip','django.zip'):
 z=zipfile.ZipFile(w/k)
 for name in z.namelist():
  if not name.endswith(('.py','.c','.h','.rst')):continue
  path=name.split('/',1)[1]
  s=z.read(name).decode('utf-8',errors='replace')
  found=set(re.findall(r'\w+',s.lower()))&words
  counts.update(found)
  names.append(path);features.append(found);bodies.append(s)
def score(i,q):
 return (0.1 if names[i].startswith(('Misc/','Doc/whatsnew/')) else 1)*sum(math.log(len(names)/counts[t]) for t in sorted(terms(q)&features[i]))/(1+len(bodies[i])/180000)**.5
ranked=[sorted(range(len(names)),key=lambda i:-score(i,q)) for q in search]
ids=list(dict.fromkeys(i for group in zip(*ranked) for i in group))
print(len(names),[names[i] for i in ids[:22]])
data=[];total=0
for i in ids:
 s=bodies[i]
 if not s.strip() or len(s)>400000 or '\x00' in s:continue
 s='\n'.join(x if len(x)<3000 else '\n'.join(textwrap.wrap(x,250)) for x in s.splitlines())
 data.append([names[i],'code',s]);total+=len(s)
 if total>6100000:break
print(len(data),total)
(w/'code.gz').write_bytes(gzip.compress(json.dumps(data).encode(),mtime=0))
(w/'ranking.json').write_text(json.dumps(dict(queries=search,ranked=[names[i] for i in ids])))
for k,digest in [('real','34f9e1c38bd6005abb31ac71877517e1311fac8a1520b42db1c5610f4dff9e4e'),('code','68d91a4e20e690c68fefe00be850c8c2570c8e2ab145ac7b5611ff4e55423c1c')]:
 if hashlib.sha256(gzip.open(w/(k+'.gz')).read()).hexdigest()!=digest:raise ValueError('Corpus hash mismatch '+k)
