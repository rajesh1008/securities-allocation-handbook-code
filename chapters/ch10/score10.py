"""Closed teaching examples. Money in pounds except Eastmere stress events in GBP millions."""
from fractions import Fraction as F
import json
from pathlib import Path

M=10**6
def hurdle(wait=0,fee=0,idle_bp=0):
    if not all(type(x)==int and x>=0 for x in (wait,fee,idle_bp)) or wait>=270:
        raise ValueError('terms')
    idle=F(12*M*wait*idle_bp,360*10000)
    return (36000+fee+idle)*360*10000/(12*M*(270-wait))

def pair(days,asset_bp,loan_bp):
    if days not in (90,360):raise ValueError('term')
    t=F(days,360)
    def loss(coupon,move):
        factor=1+t*F(coupon+move,10000)
        if factor<=0:raise ValueError('factor')
        return 12*M*t*F(move,10000)/factor
    a=loss(480 if days==90 else 420,asset_bp)
    b=loss(360,loan_bp)
    return -a,-b,b-a

def price(bp):
    q=1+F(bp,10000)
    if q<=0:raise ValueError('factor')
    return sum(v/q**t for t,v in enumerate((50000,50000,1050000),1))

D=sum(t*v/F(105,100)**(t+1) for t,v in enumerate((50000,50000,1050000),1))/M
def ledger(k,severe=False,early=False):
    events=[(1,-2-int(severe)),(2,-3),(2,2),(3,-3),(4,-1),(5,-2)]
    if early:events[1],events[2]=events[2],events[1]
    cash=10-k
    low2=cash
    stop=0 if cash<1 else None
    for day,flow in events:
        cash+=flow
        if day<=2:low2=min(low2,cash)
        if cash<1 and stop is None:stop=day
    return (5 if stop is None else max(0,stop-1),low2-1,stop)

def table(severe=False,cap=110,unit='hundredths of year',allowance=110000,early=False):
    if unit!='hundredths of year' or type(cap)!=int or type(allowance)!=int or min(cap,allowance)<0:
        raise ValueError('limit or unit')
    if type(severe)!=bool or type(early)!=bool:raise ValueError('scenario')
    rows=[]
    for k in range(11):
        days,margin,fail=ledger(k,severe,early)
        value=k*(price(600)-M)
        duration=D*k/10
        group=F(2+k,20)
        tests={'group':group<=F(35,100),'cash':margin>=0,'duration':duration<=F(cap,100),'OCI':value>=-allowance}
        rows.append(dict(notes=k,net=10000+5000*k,days=days,margin_m=margin,first_failure=fail,
                         change=value,oci=value,years=duration,group=group,reject=[i for i in tests if not tests[i]]))
    return rows

def choose(rows):
    good=[r for r in rows if not r['reject']]
    if not good:return []
    key=lambda r:(r['net'],r['margin_m'])
    best=max(map(key,good))
    return [r['notes'] for r in good if key(r)==best]

def pref(p):
    scores={r['notes']:r['net']-p*max(0,4-r['days']) for r in table() if not r['reject']}
    return [k for k,v in scores.items() if v==max(scores.values())]

def wren(bp=400,minimum=0,fee=3000):
    plans=[]
    for k in range(6):
        for loan in range(3):
            for fast in range(1+int(loan>0)):
                local=6+loan*fast-k-4
                dublin=F(M*loan*(bp-200),40000)
                london=10000*k-dublin
                if local<1 or (loan and dublin<minimum):continue
                plans.append((london+dublin-fast*fee,-loan,k,fast,london,dublin))
    total,neg,k,fast,l,d=max(plans)
    return dict(notes=k,loan_m=-neg,early=bool(fast),london=l,dublin=d,contribution=total)

if __name__=='__main__':
    result=dict(hurdles_bp=[hurdle(),hurdle(30),hurdle(30,0,390),hurdle(fee=4500)],
        pair=[pair(t,s,s) for t in (90,360) for s in (100,-100)],eastmere=table(),
        winners=[choose(table(**kw)) for kw in ({},{'severe':True},{'cap':105},{'cap':100,'allowance':75000})],
        preferences=[pref(p) for p in (4000,5000,6000)],wren=[wren(),wren(500),wren(400,12000),wren(440,12000)])
    print(json.dumps(result,default=str,indent=2))
