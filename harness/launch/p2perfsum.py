import json,glob,os,statistics,sys
sys.path.insert(0,os.path.expanduser('~/nano-arm64.XYkZ57Zv/nano-e2e-a/p2src'))
from audit import audit
B=os.path.expanduser('~/nano-arm64.XYkZ57Zv/nano-e2e-a/')
for d in sorted(glob.glob(B+'nano-e2e-p2v-*/')):
    o=d+'out/';n=os.path.basename(d[:-1])[13:]
    if not os.path.exists(o+'decode-natural.json'):continue
    J=lambda f:json.load(open(o+f))
    p=J('prime262144.json');f=J('decode-forced.json');nat=J('decode-natural.json')
    sh=[J(x) for x in sorted(os.listdir(o)) if x.startswith('short-')]
    lg=[J(x) for x in sorted(os.listdir(o)) if x.startswith('long-')]
    m1=J('prime1000000.json') if os.path.exists(o+'prime1000000.json') else None
    chap=[c for r in lg for c in r['calls'] if c['stage'] in('chapter','recover') and c['decode_tps']]
    print(n,'| prefill262K',round(p['prefill_tps']),'| forced',round(f['decode_tps'],1),'| natural',round(nat['decode_tps'],1),nat['generated'],
      '| shorts',sum(s['correct'] for s in sh),'/',len(sh),'med',round(statistics.median(s['elapsed'] for s in sh),2),
      '| long med s',round(statistics.median(r['elapsed'] for r in lg),1) if lg else None,'words',[r['words'] for r in lg],'links',sum(sum(a['linked'] for a in r['anchors']) for r in lg),
      '| chapter decode med',round(statistics.median(c['decode_tps'] for c in chap),1) if chap else None,
      '| 1M prime',round(m1['ttft'],1) if m1 else None,'| torchGiB',round(p['allocated']/2**30,2),'minAvail',round(p['minAvailable']/2**30,1))
