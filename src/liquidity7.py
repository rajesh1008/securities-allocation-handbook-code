"""Fictional Marsh morning. Sterling pounds, whole minutes in London on 17 Nov 2026."""
import csv, json
from pathlib import Path
from fractions import Fraction
from itertools import product
root=Path(__file__).resolve().parent
runs=(545,550,555)

def positive(*values):
    if any(type(x)!=int or x<=0 for x in values):
        raise ValueError('positive integers required')

def gross(face,price_ticks,haircut_bp):
    positive(face,price_ticks)
    if type(haircut_bp)!=int or not 0<=haircut_bp<=10000:
        raise ValueError('haircut basis points')
    return Fraction(face*price_ticks*(10000-haircut_bp),10**8)

def draw(face,price_ticks,haircut_bp,line=5000000,block=1):
    positive(block)
    if type(line)!=int or line<0:raise ValueError('line')
    return min(line,gross(face,price_ticks,haircut_bp))//block*block

def credit(start,parallel=True,strict=False):
    if type(start)!=int or not 0<=start<1440:raise ValueError('minute')
    replies=start+2+(max(4,7) if parallel else 4+7)
    ready=replies+2
    return next((r+4 for r in runs if ready<r or ready==r and not strict),None)

def load():
    with (root/'inventory7.csv').open() as f:return list(csv.DictReader(f))

def screen(rows):
    result={}
    for row in rows:
        k=row['lot']
        if not k or k in result:raise ValueError('missing or repeated lot')
        flags=[]
        if row['owner']!='Marsh' or row['destination']!='P':flags.append('perimeter')
        if row['terms']!='F7':flags.append('terms')
        if row['custody'] not in ('K','V'):flags.append('account')
        for field in ('eligible','free'):
            if row[field]!='yes':flags.append(field+' failed' if row[field]=='no' else field+' unresolved')
        t=None if row['start']=='' else credit(int(row['start']))
        if t is None:flags.append('no early route')
        elif t>554:flags.append('late')
        amount=draw(int(row['face']),int(row['price_ticks']),int(row['haircut_bp']))
        result[k]=dict(reasons=flags,conditional_pounds=amount,possible_minute=t,
                       timely_pounds=0 if flags else amount)
    return result

def capacity(rows):
    # At most one alternative may be used.
    return max((v['timely_pounds'] for v in screen(rows).values()),default=0)

def plan(slow=False,late=False,transfer=100000):
    events=[(540,200000),(584 if slow else 554,4752000),(555,-4700000),
            (580,-380000),(600,500000),(965 if late else 945,4350000),
            (960,-4752600),(970,transfer)]
    total=0
    path=[]
    for t,d in sorted(events):
        total+=d
        path.append((t,d,total))
    need=max(0,-min(v for _,_,v in path))
    close=total-200*(need>0)
    return dict(slow=slow,late=late,path=path,required=need,after_standby=close,
                viable_at_4600000=need<=4600000 and close>=0)

def opening(alert):
    if type(alert)!=int or not 540<=alert<1440:raise ValueError('alert minute')
    # Base day and slow loan only. Need the supplement one minute ahead.
    return max(128000,4500000*(alert+5>554),4880000*(alert+5>579))

def export():
    rows=load()
    return dict(inventory=screen(rows),single_capacity=capacity(rows),
                paths=[plan(s,l) for s,l in product((False,True),repeat=2)],
                alert_opening=[(t,opening(t)) for t in range(540,581)])

def birch(b_ready=0,short=False,fast=False,sweep=False,extra=0):
    """Yield feasible (A start, B start, A credit, B credit). Extra retained through 20."""
    if b_ready not in (0,1) or type(extra)!=int or extra<0:raise ValueError('terms')
    for a,b in product(range(4,21),range(b_ready,21)):
        end_a,end_b=a+6,b+5-int(short)
        if a<end_b and b<end_a:continue
        ta,tb=end_a+4-int(fast),end_b+8
        def balance(t):
            return extra+1200000*(ta<=t)+900000*(tb<=t and not (sweep and tb<13))
        if balance(14)>=1100000 and balance(19)>=1950000:yield a,b,ta,tb

if __name__=='__main__':
    data=export()
    data['birch']=[dict(ready=t,short=c,fast=f,sweep=s,paths=list(birch(t,c,f,s)))
                   for t,c,f,s in product((0,1),(False,True),(False,True),(False,True))]
    print(json.dumps(data,indent=2))
