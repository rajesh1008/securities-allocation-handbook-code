"""Orchard fixed scenarios. Exact decimals in pounds. No orders."""
import json
from decimal import Decimal as D,ROUND_HALF_UP,ROUND_FLOOR
from datetime import date,timedelta
from cases import minutes

def principal(face,a,b):
    if not 0<=b<=a<=1 or face<=0: raise ValueError('repayment-only pool')
    return face*(a-b)

def quote32(whole,ticks):
    if type(ticks)!=int or type(whole)!=int or whole<0 or not 0<=ticks<32:raise ValueError('quote')
    return D(whole)+D(ticks)/32

def consideration(price,basis,factor=D('0.77'),blocks=4):
    if basis not in ('original','current') or not 0<factor<=1 or price<=0 or type(blocks)!=int or blocks<1:raise ValueError('quote basis')
    return blocks*250000*(factor if basis=='current' else D(1))*price/100

def invoice(price,basis):
    return (consideration(price,basis)+D('87.50')).quantize(D('.01'),rounding=ROUND_HALF_UP)
def capacity(n,haircut):
    if not 0<=haircut<=1 or type(n)!=int or n<0:raise ValueError('capacity')
    if n==0:return D(0)
    return (consideration(D('97.625'),'current',blocks=n)*(1-haircut)).quantize(D('.01'),rounding=ROUND_FLOOR)

def jointday():
    d=date(2026,9,25)
    while d<date(2026,9,30):
        d+=timedelta(days=1)
        if d.weekday()<5 and d.day not in {28,29}:return d.isoformat()
    raise ValueError('calendar ends')

def allocation(at,accepted='09:34',haircut=D('.08'),demand=D('600000')):
    t=minutes(at)
    if not 520<=t<=600 or demand<=0:raise ValueError('review scope')
    settled=['O1','O2','O3','O4']
    if t>=566:settled+=['N1','N2']
    free=settled[1:]
    eligible=free if t>=max(571,minutes(accepted)) else free[:3]
    by_deadline=eligible if t+15<=600 else []
    n=next((j for j in range(1,len(by_deadline)+1) if capacity(j,haircut)>=demand),0)
    return dict(at=at,settled=settled,free=free,eligible=eligible,chosen=by_deadline[:n],
          status='DRAFT' if n else 'HOLD',eligible_value=capacity(len(eligible),haircut),
          timely_capacity=capacity(len(by_deadline),haircut),assigned_capacity=capacity(n,haircut),
          gap=max(D(0),demand-capacity(len(by_deadline),haircut)))

def report():
    return dict(distribution=principal(1000000,D('.80'),D('.77')),
        quotes=[invoice(D(x),basis) for x,basis in [('97.625','current'),('75.17125','original'),('97.63','current'),('75.17','original')]],
        day=jointday(),on_time=[allocation(t) for t in ('09:00','09:26','09:34','09:45')],
        late=[allocation(t,'09:46') for t in ('09:45','09:46')],stress=allocation('09:45',haircut=D('.21')))
if __name__=='__main__':print(json.dumps(report(),indent=2,default=str))
