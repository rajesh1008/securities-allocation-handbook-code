"""I4 and related exercises. Use Fraction throughout and round displays only."""
import csv,json
from fractions import Fraction as F
from pathlib import Path
home=Path(__file__).resolve().parent
def growth(bp):
    if type(bp)!=int or bp<=-10000:raise ValueError('basis points')
    return 1+F(bp,10000)
def states(path=home/'i4.csv'):
    with open(path) as fp:
        rows=list(csv.DictReader(fp))
    if len(rows)!=2 or {r['state'] for r in rows}!={'strong','weak'}:raise ValueError('state keys')
    data={r['state']:(growth(int(r['buyer_bp'])),growth(int(r['loan_bp'])),F(r['weight_pct'])/100) for r in rows}
    if any(t[2]<=0 for t in data.values()) or sum(t[2] for t in data.values())!=1:raise ValueError('weights')
    return data
def cross(start,end,paid=True):
    # Endpoints just after any due coupon. Only the one intervening payment is modelled.
    if not (0<=start<360 and start<end<720):raise ValueError('days')
    buy=198000+F(8000*start,360)
    sale=197200+F(8000*(end%360),360)
    due=8000 if end>=360 else 0
    return dict(buy=buy,sale=sale,cash=sale-buy+(due if paid else 0),outstanding=0 if paid else due)
def invoice(day,last):
    if not 0<=day<360 or not 0<=last<360:raise ValueError('day')
    entitled=day<=last
    return 198000+F(8000*(day if entitled else day-360),360),8000 if entitled else 0
def premium(c=6):
    end=(100+c)/growth(400)
    cost=(c+end)/growth(400)
    return dict(cost=cost,end=end,net=c+end-cost*growth(450))
def bridge(short=300,long=600):
    a,b=growth(short),growth(long)
    p=100/b**2
    anchor=100/b
    return dict(open=p,anchor=anchor,frozen=100/a,roll=100/a-anchor,delivery=p*a,forward=b*b/a-1)
def package(coupon,buyer,bridge=False):
    # thousands of GBP
    gap=max(60-coupon,0)
    return dict(relative=coupon+buyer-1030,duplicate=2*coupon+buyer-1030,
                closing=coupon+buyer-60-(F(9,10) if gap else 0) if not gap or (gap<=30 and bridge) else None)
def rows(late=False,reserve=15000,line=600000,path=home/'i4.csv'):
    if reserve<0 or line<0:raise ValueError('limit')
    data=states(path)
    cost=4000/growth(300)+104000/growth(600)**2
    for n in range(7):
        fee=500+100*n if n else 0
        net={s:104000*n/y+4000*n-cost*n*f-fee for s,(y,f,w) in data.items()}
        draw=max(0,(4000*n if late else 0)-min(net.values()))
        yield dict(lots=n,cost=cost*n,fee=fee,**net,mean=sum(net[s]*data[s][2] for s in net),
                   draw=draw,passes=cost*n<=line and draw<=reserve)
def best(**kw):
    return max((row for row in rows(**kw) if row['passes']),key=lambda r:r['mean'])['lots']
def risk(bump):
    base=1050000/growth(500)
    full=1050000/growth(500+bump)
    return dict(bump_bp=bump,value=full,loss=base-full,estimate=base*F(bump,10500))
def duration(c):
    if type(c)!=int or c<0:raise ValueError('annual coupon')
    def price(bp):
        g=growth(bp)
        return c/g+(100+c)/g**2
    v=price(500)
    wait=(c/growth(500)+2*(100+c)/growth(500)**2)/v
    modified=wait/growth(500)
    return dict(price=v,wait=wait,modified=modified,fixed_cost=modified*100,
                fixed_face=modified*v,two_sided_face=(price(499)-price(501))*5000,
                stress=1000000*(1-price(800)/v))
def report():
    return dict(bonds=[duration(c) for c in (0,5,10)],cross=cross(315,405),missing=cross(315,405,False),premium=premium(),zero=bridge(),
                forward_coupon=104000*growth(300)/growth(600)**2,
                harbour=package(80,940),meadow=package(30,1010,True),
                timely=best(),late=best(late=True),risk=[risk(i) for i in [-1,0,1,100,300]])
def export(folder):
    for title,seq in [('timely',rows()),('late',rows(True)),('risk',[risk(i) for i in range(-1500,2001,10)])]:
        with (folder/('i4-'+title+'.csv')).open('w') as f:
            w=None
            for r in seq:
                if w is None:w=csv.DictWriter(f,fieldnames=list(r));w.writeheader()
                w.writerow(r)
if __name__=='__main__':
    export(home.parent/'evidence')
    print(json.dumps(report(),default=lambda v:round(float(v),9),indent=2))
