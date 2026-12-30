"""Conservative, auditable extraction layer for short literal answers."""
import re
from evidence import Session
from retrieval import terms

def conflicts(q,hits):
    # Only flag parallel two-line records with the same header and same
    # field template. A different version/header or an explicit file changes scope.
    if any(h.path in q for h in hits):return []
    seen={}
    for h in hits:
        if len(h.lines)!=2 or h.start!=1 or h.lines[0]!=hits[0].lines[0]:continue
        header,line=h.lines
        if not terms(header)&terms(q) or not terms(line)&terms(q):continue
        # Identify a single differing numeric or alphanumeric field.
        tokens=list(re.finditer(r'\b[\w-]*\d[\w-]*(?:\.\d+)?\b',line))
        if len(tokens)!=1:continue
        m=tokens[0]
        key=(h.kind,header,line[:m.start()],line[m.end():])
        cite=dict(path=h.path,line=2,quote=line,sha256=h.digest,value=m[0])
        if key in seen and seen[key]['value']!=m[0]:return [seen[key],cite]
        seen[key]=cite
    return []

def adjudicate(q,hits,answer,finish,count=1):
    if finish=='stop' and count==1:
        pair=conflicts(q,hits)
        if pair:
            return 'CONFLICT',dict(status='abstain',reason='CONFLICT',citations=pair,rule='parallel records')
    # Strip a denominator only when requested as a size, not a rate.
    rows=[]
    for row in answer.splitlines():
        if row.count('|')==1:
            val,ref=map(str.strip,row.split('|'))
            size=re.fullmatch(r'(\d+(?:\.\d+)?\s+(?:[KMGT]i?B|bytes))\s+per\s+\w+',val)
            if size and re.search(r'\b(size|grootte)\b',q,re.I):val=size[1]
            numeric=re.fullmatch(r'(\d+)\s+(?:euro|EUR|dollars?|USD)',val,re.I)
            if numeric and re.search(r'\b(alleen het getal|number only|digits only)\b',q,re.I):val=numeric[1]
            row=val+' | '+ref
        rows.append(row)
    result='\n'.join(rows)
    check=Session.check(q,hits,result,finish,count)
    if check['status']=='literal_match' and count==1 and re.search(r'\bHTTP status\b',q,re.I):
        c=check['citations'][0]
        if not re.fullmatch('[1-5][0-9]{2}',c['value']) or 'http' not in c['quote'].lower():
            check=dict(status='review',reason='unexpected status evidence',citations=[])
    return result,check

class GuardedSession(Session):
    def ask(self,request,q,label,count=1,budget=96):
        ids,hits=self.prepare(q,count,budget)
        if not ids:return dict(status='abstain',reason='no fitting evidence',citations=[],candidates=[])
        r=request(ids,budget,label,True)
        answer=r['raw'].split('</s>')[0].strip()
        _,checked=adjudicate(q,hits,answer,r['finish'],count)
        checked['candidates']=[dict(path=h.path,line=h.start,sha256=h.digest) for h in hits]
        return checked
