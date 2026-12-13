"""C005. All scenarios fictional. Annual rates are in basis points, amounts GBP."""
import csv,json,math
from pathlib import Path
home=Path(__file__).resolve().parent
def g(bp):
    if type(bp) not in (int,float) or not math.isfinite(bp) or bp<=-10000:raise ValueError('rate in basis points')
    return 1+bp/10000
def factors(a,b,kind='spot'):
    first=1/g(a)
    if kind=='spot': second=1/g(b)**2
    elif kind=='par': second=(1-b/10000*first)/g(b)
    else:raise ValueError('quote')
    if second<=0:raise ValueError('nonpositive discount factor')
    return first,second
def asset(a,b,kind='spot',coupon=50000):
    x,y=factors(a,b,kind)
    return coupon*x+(1000000+coupon)*y
def between(a,b,t,method):
    if not 1<=t<=2:raise ValueError('outside brackets')
    x,y=factors(a,b)
    w=t-1
    if method=='rate':d=g((1-w)*a+w*b)**(-t)
    elif method=='growth':d=x**(1-w)*y**w
    elif method=='price':d=(1-w)*x+w*y
    else:raise ValueError('method')
    return 1000000*d
def price(bp,mode='choice',strike=100,fee=0):
    if mode not in ('choice','fixed','announced') or min(strike,fee)<0:raise ValueError('terms')
    interest=5
    continuation=105/g(bp)
    call=mode=='announced' or (mode=='choice' and strike+fee<continuation)
    return (interest+(strike if call else continuation))/g(bp),call
def pool(bp,share):
    if not 0<=share<=1:raise ValueError('fraction of eligible principal')
    early=800000*share
    remaining=800000-early
    first=260000+early
    second=remaining*1.06
    return dict(first=first,second=second,remaining=remaining,value=(first+second/g(bp))/g(bp))
def group(bp,amount):
    if not 0<=amount<=800000:raise ValueError('composition')
    a,b={400:(.90,.10),500:(.45,.05)}[bp]
    return pool(bp,(a*amount+b*(800000-amount))/800000)
def portfolio(n,bp):
    if type(n)!=int or not 0<=n<=10:raise ValueError('lot count')
    return n*1000*price(bp)[0]+(10-n)*105000/g(bp)
def limit(n):
    down,base,up,far=[portfolio(n,r) for r in (499,500,501,800)]
    s=(down-up)/2
    loss=base-far
    actual=base-up
    return dict(n=n,central=s,up_loss=actual,stress=loss,r5=s<=120 and loss<=40000,
                amendment=s<=120 and loss<=40000 and actual<=120)
def curve(b):
    base=asset(500,500)
    down,up=asset(499,499),asset(501,501)
    linear=b*(down-up)/2
    return dict(bp=b,straight_loss=linear,bent_loss=linear-b*b*((down+up)/2-base),
                full_loss=base-asset(500+b,500+b),straight_price=price(500+b,'fixed')[0],
                callable_price=price(500+b)[0])
def mandate(sold,blocked):
    free={'A3','A4','A5','A6'}
    if len(set(sold+blocked))!=len(sold+blocked) or not set(sold+blocked)<=free:raise ValueError('inventory conflict')
    return 6-len(sold),2+len(sold),4-len(sold+blocked)
def export():
    for name,rows in [('r5',[limit(n) for n in range(11)]),('shock5',[curve(b) for b in range(-500,501,5)]),
                      ('fen',[dict(bp=b,share=s,**pool(b,s)) for b,s in [(400,.65),(500,.25),(600,.05),(700,.05)]]),
                      ('dealers',[dict(kind=k,first_bp=a,second_bp=b,loss=1000000-asset(a,b,k)) for k in ('spot','par') for a in [400,500,501,600] for b in [400,500,501,600]])]:
        with (home.parent/'evidence'/(name+'.csv')).open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]))
            w.writeheader(); w.writerows(rows)
    return dict(midpoint={k:between(400,600,1.5,k) for k in ['growth','price','rate']},
        maximum={k:max(n for n in range(11) if limit(n)[k]) for k in ['r5','amendment']},
        stress=curve(300),group=[group(400,x) for x in [420000,450000,470000]])
if __name__=='__main__':print(json.dumps(export(),indent=2))
