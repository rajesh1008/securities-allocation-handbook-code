"""Hand optimisation. All money in millions of pounds. No trading interface."""
import csv
from fractions import Fraction as F
from itertools import combinations
import json
from pathlib import Path
import sys

def case(**edits):
    d=json.loads(Path(__file__).with_suffix('.json').read_text())
    assert (d.pop('case'),d.pop('unit'),d.pop('duration_unit'))==('M1','GBP million','years')
    if not edits.keys()<=d.keys():
        raise ValueError('unknown input')
    d.update(edits)
    if any(not isinstance(v,str) for v in d.values()):
        raise TypeError('use source text')
    q={k:F(v) for k,v in d.items()}
    if q['budget']<=0 or min(q['min_cash'],q['min_bond'])<0:
        raise ValueError('invalid money limits')
    return q

def interval(q):
    total=q['budget']
    low,high=q['min_bond'],total-q['min_cash']
    change=q['bond_duration']-q['cash_duration']
    room=total*(q['cap']-q['cash_duration'])
    if change>0:
        high=min(high,room/change)
    elif change<0:
        low=max(low,room/change)
    elif room<0:
        return None
    return (low,high) if low<=high else None

def ends(q):
    span=interval(q)
    if span is None:
        return None
    diff=q['bond_rate']-q['cash_rate']
    value=lambda b:q['budget']*q['cash_rate']+b*diff
    best=max(value(b) for b in span)
    return best,sorted({b for b in span if value(b)==best})

def grid(q,step=F(1)):
    if type(step) not in (int,F) or step<=0:
        raise ValueError('positive exact bond step required')
    for i in range(q['budget']//step+1):
        b=i*step
        c=q['budget']-b
        amount=c*q['cash_duration']+b*q['bond_duration']
        failures=[]
        if c<q['min_cash']: failures.append('cash')
        if b<q['min_bond']: failures.append('bond')
        if amount>q['budget']*q['cap']: failures.append('duration')
        yield (c,b,amount,c*q['cash_rate']+b*q['bond_rate'],'|'.join(failures))

def grid_best(q,step=F(1)):
    allowed=[(income,b) for c,b,a,income,f in grid(q,step) if not f]
    if not allowed:return None
    best=max(allowed)[0]
    return best,[b for v,b in allowed if v==best]

SERVICE=((-1,0,-30),(0,-1,0),(1,1,100),(0,1,50),(1,2,130))

def crossings(rows=SERVICE):
    points=set()
    for (a,b,h),(d,e,k) in combinations(rows,2):
        det=a*e-b*d
        if not det:continue
        x,y=F(h*e-b*k,det),F(a*k-h*d,det)
        if all(u*x+v*y<=r for u,v,r in rows):points.add((x,y))
    return sorted(points)

def corners(rate,rows=SERVICE):
    # Only for the bounded examples in the lesson.
    scored=[(c/50+rate*b,(c,b)) for c,b in crossings(rows)]
    if not scored:return None
    top=max(scored)[0]
    return top,[p for v,p in scored if v==top]

def service_grid(rate,service=True):
    # Quoted rate in annual pounds per pound. Independent direct conditions.
    top=None
    wins=[]
    for c in range(101):
        for b in range(101):
            if c<30 or b>50 or c+b>100:continue
            if service and c+2*b>130:continue
            pennies=c*2+b*(100*rate)
            if top is None or pennies>top:top,wins=pennies,[]
            if pennies==top:wins.append((c,b))
    return F(top,100),wins

def report():
    q=case()
    alt=case(cash_duration='0.20',bond_duration='4.40')
    return dict(unit='GBP million per year, then winning bond amounts in GBP million',
                base=ends(q),grid=grid_best(q),permitted=sum(not r[-1] for r in grid(q)),
                changed=ends(alt),whole=grid_best(alt),tenths=grid_best(alt,F(1,10)),
                service_order='cash, bonds',vertices=crossings(),
                service={k:dict(ends=corners(F(k)),grid=service_grid(F(k))) for k in ('0.05','0.04','0.03')})

if __name__=='__main__':
    if sys.argv[1:]==['--grid']:
        w=csv.writer(sys.stdout,lineterminator='\n')
        w.writerow(['cash_m','bond_m','duration_m_years','annual_m','failed'])
        w.writerows(grid(case()))
    else:
        print(json.dumps(report(),default=str,indent=2))
