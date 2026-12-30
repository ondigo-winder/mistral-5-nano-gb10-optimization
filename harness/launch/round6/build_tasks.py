import json,gzip,ast,random,re,subprocess,sys,textwrap
import pandas as pd
rng=random.Random(7)
tasks=[];gold={}
# A: bug localisation + fix in real library code (CPython/Django from the code corpus)
rows=json.loads(gzip.open('/work/p2/inputs/code.gz').read())
MUT=[(r' < ',' <= '),(r' <= ',' < '),(r' > ',' >= '),(r' >= ',' > '),(r' == ',' != '),(r' != ',' == '),(r' and ',' or '),(r' or ',' and '),
     (r' \+ 1\b',' - 1'),(r' - 1\b',' + 1'),(r'\bTrue\b','False'),(r'\bFalse\b','True'),(r'\bnot ','')]
cands=[]
for path,kind,src in rows:
    if not path.endswith('.py') or 'test' in path.lower():continue
    try:tree=ast.parse(src)
    except Exception:continue
    lines=src.splitlines()
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and 8<=node.end_lineno-node.lineno+1<=40:
            body=lines[node.lineno-1:node.end_lineno]
            if any('"""' in l or "'''" in l for l in body[1:]) and sum('"""' in l for l in body)>2:continue
            cands.append((path,node.name,body))
rng.shuffle(cands)
for path,name,body in cands:
    if sum(1 for t in tasks if t['set']=='bugfix')>=60:break
    opts=[]
    for i,l in enumerate(body[1:],1):
        s=l.split('#')[0]
        if s.strip().startswith(('"','\'')):continue
        for a,b in MUT:
            if re.search(a,s):opts.append((i,a,b))
    if not opts:continue
    i,a,b=rng.choice(opts)
    new=re.sub(a,b,body[i],count=1)
    if new==body[i] or sum(1 for l in body if l.strip()==body[i].strip())>1:continue
    mut=body[:i]+[new]+body[i+1:]
    try:ast.parse(textwrap.dedent('\n'.join(mut)))
    except Exception:continue
    import io,tokenize
    def strs(lines):
        try:return [t.string for t in tokenize.generate_tokens(io.StringIO(textwrap.dedent('\n'.join(lines))+'\n').readline) if t.type in (tokenize.STRING,tokenize.COMMENT)]
        except Exception:return None
    a0=strs(body);a1=strs(mut)
    if a0 is None or a0!=a1:continue
    num='\n'.join(f'{k+1:3d}| {l}' for k,l in enumerate(mut))
    tid=f'bugfix-{len(gold):03d}'
    tasks.append(dict(id=tid,set='bugfix',prompt=f'The following Python function from {path} contains exactly one bug: a single operator, keyword or constant on one line was changed. Find the bug.\n\n```python\n{num}\n```\n\nEnd your answer with one line of JSON only: {{"line": <line number>, "fixed": "<the corrected line, without the line number prefix>"}}'))
    gold[tid]=dict(line=i+1,original=body[i].strip(),mutated=new.strip(),path=path,func=name)
# B: HumanEval (all 164)
he=pd.read_parquet('/tmp/he.parquet')
for _,r in he.iterrows():
    tid='humaneval-'+r.task_id.split('/')[1]
    tasks.append(dict(id=tid,set='humaneval',prompt='Complete the following Python function. Return the complete function (with any imports it needs) in a single ```python code block.\n\n```python\n'+r.prompt+'```'))
    gold[tid]=dict(prompt=r.prompt,test=r.test,entry=r.entry_point)
# C: MBPP sanitized, first 100
mb=pd.read_parquet('/tmp/mbpp.parquet')
for _,r in mb.head(100).iterrows():
    tid=f'mbpp-{r.task_id}'
    tasks.append(dict(id=tid,set='mbpp',prompt=r.prompt+'\nYour code should pass this test:\n'+r.test_list[0]+'\nReturn the function in a single ```python code block.'))
    gold[tid]=dict(tests=list(r.test_list),imports=list(r.test_imports))
# D: output prediction on HumanEval reference solutions (trusted code), 80 tasks
n=0
for _,r in he.iterrows():
    if n>=80:break
    t=ast.parse(r.test);call=None
    for node in ast.walk(t):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='candidate':call=node;break
    if call is None:continue
    call.func=ast.Name(r.entry_point);expr=ast.unparse(call)
    code=r.prompt+r.canonical_solution+f'\nprint(repr({expr}))\n'
    try:res=subprocess.run([sys.executable,'-I','-c',code],capture_output=True,text=True,timeout=5)
    except subprocess.TimeoutExpired:continue
    out=res.stdout.strip()
    if res.returncode or not out or len(out)>200:continue
    tid=f'predict-{r.task_id.split("/")[1]}'
    tasks.append(dict(id=tid,set='predict',prompt='What does the following Python program print? Work it out by reasoning, without running it.\n\n```python\n'+code+'```\n\nEnd your answer with one line: ANSWER: <the exact printed output>'))
    gold[tid]=dict(expected=out);n+=1
json.dump(tasks,open('/work/p6/tasks.json','w'));json.dump(gold,open('/work/p6/gold.json','w'))
import collections;print(collections.Counter(t['set'] for t in tasks),len(tasks))
print(tasks[0]['prompt'][:900]);print(gold[tasks[0]['id']])
