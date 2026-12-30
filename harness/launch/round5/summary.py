"""Round-5 summary: SYNTHETIC agent-platform workload per engine variant (rank 0), rank agreement via scenario hashes."""
import json,glob,os,csv
R='/work/p5/res/results'
rows=[]
for d in sorted(glob.glob(R+'/nano-e2e-p5-*')):
    v=os.path.basename(d).replace('nano-e2e-p5-','')
    A=[]
    for r in range(4):
        p=f'{d}/rank{r}/out/agent.json'
        A.append(json.load(open(p))['summary'] if os.path.exists(p) else None)
    if not A[0]:
        rows.append(dict(variant=v,error=open(f'{d}/rank0/log-extract.txt').read()[-300:]));continue
    for sc,s in A[0].items():
        if not isinstance(s,dict) or 'wall_s' not in s:continue
        same=all(a and a.get(sc,{}).get('hash')==s['hash'] for a in A)
        rows.append(dict(variant=v,scenario=sc,prime_s=round(s['prime_s'],1) if s['prime_s'] else '',wall_s=round(s['wall_s'],1),agg_out_tps=round(s['agg_out_tps'],1),
            tps_p50=round(s['tps_p50'],1),turn_p50=round(s['turn_latency_p50'],1),turn_p90=round(s['turn_latency_p90'],1),ttft_p50=round(s['ttft_p50'],2),
            ttft_p90=round(s['ttft_p90'],2),turn_mean=round(s['turn_mean'],1),proj42=round(s['projected_42_turns_s']),prompt_p50=s['prompt_p50'],ranks_identical=same))
keys=[];[keys.extend(k for k in r if k not in keys) for r in rows]
os.makedirs('/work/p5/res',exist_ok=True)
w=csv.DictWriter(open('/work/p5/res/agent-round5.csv','w',newline=''),fieldnames=keys);w.writeheader();w.writerows(rows)
for sc in sorted({r.get('scenario') for r in rows if r.get('scenario')}):
    print('==',sc)
    for r in rows:
        if r.get('scenario')==sc:print('  ',r['variant'].ljust(11),'prime',r['prime_s'],'wall',r['wall_s'],'agg',r['agg_out_tps'],'tps',r['tps_p50'],'turn p50/p90',r['turn_p50'],r['turn_p90'],'mean',r['turn_mean'],'ttft',r['ttft_p50'],r['ttft_p90'],'proj42',r['proj42'],'ok' if r['ranks_identical'] else 'RANKDIFF')
for r in rows:
    if 'error' in r:print(r['variant'],'ERROR',r['error'])
