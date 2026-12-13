"""Closed Friday exercise. Times are UTC on 9 October 2026. No external action."""
from pathlib import Path
import csv,json,itertools
from fractions import Fraction as F
home=Path(__file__).resolve().parent
def mixes(price=104000):
    if price<=0:raise ValueError('price')
    for c in range(1000000//price+1):
        for s in range(11):
            cash=1000000-c*price-s*100000
            if cash>=0:yield c,s,cash
def target(rule,price=104000):
    rows=list(mixes(price))
    if rule=='cap':return max(r for r in rows if r[0]*price<=400000)
    if rule=='nearest':return min(rows,key=lambda r:(abs(r[0]*price-400000),r[2]))
    if rule=='all':return min(rows,key=lambda r:abs(r[0]*price-400000)+abs(r[1]*100000-600000)+r[2])
    if rule=='exact':return max(r for r in rows if not r[2])
    raise ValueError('rule')
def bridge(settled,pending):return tuple(t-s-p for t,s,p in zip(target('cap'),settled,pending,strict=True))
def beck(n,minimum=2):
    if type(n)!=int or not 2<=n<=10:raise ValueError('closing count')
    q=n-2
    return dict(issuer=10*n<=38,duration=40*n<=145,ticket=q==0 or q>=minimum,cash=q*100000<=180000)
def cover(c=104000,s=100000,n=3):
    if min(c,s,n)<0 or type(n)!=int:raise ValueError('inputs')
    return min(277500,n*c*F(9,10))+s*F(19,20)
def assignments(lists,blocked=()):
    if not lists or any(row is None for row in lists):raise ValueError('missing permission')
    return [r for r in itertools.product(*lists) if len(set(r))==len(r) and not set(r).intersection(blocked)]
def remedies(extra=0):
    if extra<0:raise ValueError('extra cash')
    return [(deadline,cost,all(t+2<=deadline for t in (9,13))) for deadline,cost in [(11,450),(15,610)]]+[(3,540+130*(extra<91000),True)]
def minute(s):
    h,m=map(int,s.split(':'))
    if not (0<=h<24 and 0<=m<60):raise ValueError('clock')
    return h*60+m
def events():
    with (home/'friday.csv').open() as f:return list(csv.DictReader(f))
def view(at,known,packet=None):
    a,k=minute(at),minute(known)
    if a>k:raise ValueError('future')
    parent={f'A{i}' for i in range(1,8)}|{'S8'}
    sub={'R1','R2'}
    locks={}; buyer=230000;seller=32000
    terms=accepted=False
    seen={}
    for e in sorted(events() if packet is None else packet,key=lambda t:(minute(t['effective']),t['event'])):
        if minute(e['effective'])>a or minute(e['known'])>k:continue
        key=e['event']
        if key in seen:
            if seen[key]!=e:raise ValueError('conflicting receipt')
            continue
        seen[key]=e
        x=e['action'];ids=e['lots'].split();lots=set(ids);amount=int(e['pounds'])
        if len(lots)!=len(ids) or amount<0:raise ValueError('invalid input')
        if x=='terms':terms=True
        elif x=='customer':buyer-=amount
        elif x=='credit':buyer+=amount
        elif x in ('old','sale_hold','cover_hold'):
            if not lots or not lots<=parent or lots.intersection(locks):raise ValueError('unavailable')
            if x=='cover_hold' and (not terms or lots!={'A3','A6','A7','S8'}):raise ValueError('C6 terms')
            if x=='sale_hold' and lots!={'A4','A5'}:raise ValueError('X6 terms')
            locks.update(dict.fromkeys(sorted(lots),x))
        elif x=='settle':
            if lots!={'A4','A5'} or amount!=208000 or any(locks.get(i)!='sale_hold' for i in lots):raise ValueError('settlement')
            buyer-=amount;seller+=amount
            parent-=lots;sub|=lots
            for i in lots:del locks[i]
        elif x in ('accept','release'):
            if lots!={'A3','A6','A7','S8'} or any(locks.get(i)!='cover_hold' for i in lots):raise ValueError('C6 mismatch')
            if x=='release':
                if not accepted:raise ValueError('acceptance missing')
                for i in lots:del locks[i]
            accepted=x=='accept'
        else:raise ValueError(x)
        if buyer<0:raise ValueError('unfunded')
    return dict(at=at,known=known,parent=sorted(parent-{'S8'}),sub=sorted(sub),free=sorted(parent-{'S8'}-locks.keys()),locks=locks,buyer=buyer,seller=seller,active_cover=accepted)
def export():
    times=['09:40','09:45','10:00','10:12','10:21','10:23','10:28','15:05','15:09']
    rows=[view(t,t) for t in times]+[view('15:05','15:10')]
    (home.parent/'evidence'/'friday.json').write_text(json.dumps(rows,indent=2))
    with (home.parent/'evidence'/'cover6.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['price_gbp','recognised_gbp'])
        for p in range(100000,104001,10):w.writerow([p,float(cover(p))])
    return dict(targets={k:target(k) for k in ['cap','nearest','all','exact']},beck=[beck(n) for n in (2,3,4)],routes=remedies(),
                north=assignments([['Elm','Ash'],['Elm'],['Ash','Yew']]))
if __name__=='__main__':print(json.dumps(export(),indent=2))
