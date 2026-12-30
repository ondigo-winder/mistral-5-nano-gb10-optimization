"""After TP4 run, compare directories with layout ROOT/1/0, ROOT/1/1, ... ROOT/2/3 (profile/rank)."""
import json,csv,sys
from pathlib import Path
from audit import audit
def compare(base,root):
 rows=[]
 for pid in ('1','2'):
  d=base[pid]
  def read(name):
   records=[json.loads((root/pid/str(i)/name).read_text()) for i in range(4)]
   for i,x in enumerate(records):
    assert x['rank']==i
    assert all(x.get(k)==records[0].get(k) for k in ('text','review','status','checks','fingerprint','prompt_hash'))
    assert [a['prompt_hash'] for a in x.get('calls',[])]==[a['prompt_hash'] for a in records[0].get('calls',[])]
   return records[0]
  for name in ['prime262144.json','prime1000000.json','codeprime1000000.json']:
   assert read(name)['fingerprint']==d[name]['fingerprint']
  for name,old in sorted(d.items()):
   if not name.startswith(('short-','long-','deep-')):continue
   r=read(name)
   assert r['q']==old['q']
   short=name.startswith('short')
   def measure(x):
    return int(x['correct']) if short else (x['old_linked'] if 'old_linked' in x else sum(y['linked'] for y in audit(x)))
   rows.append(dict(profile=pid,case=name,metric='exact' if short else 'linked',old=measure(old),new=measure(r),
     old_words=old.get('words'),new_words=r.get('words'),status=r.get('status',r.get('review',{}).get('status')),
     elapsed=r['elapsed'],calls=len(r['calls']),checks=len(r['checks'])))
 assert len(rows)==106
 with (root/'comparison.csv').open('w',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
if __name__=='__main__':compare(json.loads(Path(sys.argv[1]).read_text()),Path(sys.argv[2]))
