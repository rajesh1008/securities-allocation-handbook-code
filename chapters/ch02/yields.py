"""Annual periods with positive promised receipts only."""
import math,json
def price(rate,flows=(6,106)):
    if not flows or any(x<=0 or not math.isfinite(x) for x in flows) or not math.isfinite(rate) or rate<=-1:
        raise ValueError('positive cash, rate above -1')
    return sum(x/(1+rate)**i for i,x in enumerate(flows,1))
def solve(p,flows=(6,106),lo=-.5,hi=1.0):
    if not math.isfinite(p) or p<=0 or not price(lo,flows)>=p>=price(hi,flows):raise ValueError('outside bracket')
    for _ in range(70):
        m=(lo+hi)/2
        if price(m,flows)>p:lo=m
        else:hi=m
    return (lo+hi)/2
def root(p):
    if p<=0:raise ValueError('price')
    return (6+math.sqrt(36+424*p))/(2*p)-1
def growth(p,r):
    if p<=0 or r<=-1:raise ValueError('inputs')
    return math.sqrt((106+6*(1+r))/p)-1
def report():
    return dict(one_year=[dict(price=p,current=6/p,rate=solve(p,(106,))) for p in [96,100,104,106,108]],
       two_year=[dict(price=price(y),rate=solve(price(y)),oracle=root(price(y))) for y in (-.01,0,.05,.07,.1)],
       reinvestment=[dict(r=r,annual=growth(price(.05),r)) for r in (0,.05,.09)])
if __name__=='__main__':print(json.dumps(report(),indent=2))
