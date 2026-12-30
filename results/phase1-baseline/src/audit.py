import re
anchors={
'contract':[('pretzel.txt',377,r'twenty|20 year'),('pretzel.txt',535,r'twelve|12 months'),('pretzel.txt',1357,r'two percent|2%'),('array.txt',2805,r'New York'),('array.txt',1647,r'redact|omitt|undisclos|\[\s*\*\s*\]'),('array.txt',2866,r'substantially all')],
'code':[('thread.py',146,r'32'),('thread.py',218,r'BrokenThreadPool'),('base.py',70,r'300'),('locmem.py',41,r'move_to_end'),('locmem.py',92,r'zero|== 0|\b0\b'),('locmem.py',98,r'popitem')],
'general':[('alice.txt',101,r'marmalade'),('alice.txt',119,r'latitude|longitude'),('alice.txt',1800,r'Elsie|Lacie|Tillie'),('alice.txt',1806,r'treacle'),('alice.txt',2089,r'flamingo'),('alice.txt',2090,r'arch')],
'tech':[('rfc8259.txt',327,r'unique'),('rfc8259.txt',353,r'order'),('rfc8259.txt',384,r'NaN|Infinity'),('rfc8259.txt',427,r'53|9007199254740991'),('rfc8259.txt',502,r'BOM|byte.order'),('rfc8259.txt',554,r'extension')],
'cpython':[('decoder.py',341,r'extra data|trailing'),('decoder.py',355,r'StopIteration'),('scanner.py',57,r'NaN|parse_constant'),('_json.c',864,r'parse_constant'),('_json.c',367,r'strict|control'),('decoder.py',338,r'whitespace|_w\(')],
'django':[('base.py',732,r'savepoint'),('base.py',416,r'rollback|rolled back'),('base.py',734,r'manual|autocommit'),('base.py',757,r'order|FIFO|pop\(0\)'),('testcases.py',1468,r'captureOnCommitCallbacks'),('transaction_hooks/tests.py',111,r'rolled_back_savepoint|discard|rollback|rolled back')]}
def audit(r):
 tests=[]
 for path,line,pattern in anchors[r['tag'].split('-')[-1]]:
  ids=[i for i,h in enumerate(r['sources'],1) if h['path'].endswith(path) and h['start']<=line<h['start']+len(h['lines'])]
  paras=[s for s in re.split(r'\n\s*\n',r['text']) if re.search(pattern,s,re.I)]
  linked=any(f'[S{i}]' in s for s in paras for i in ids)
  tests.append(dict(file=path,line=line,pattern=pattern,retrieved=bool(ids),mentioned=bool(paras),linked=linked))
 return tests
