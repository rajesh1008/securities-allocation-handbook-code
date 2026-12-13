"""Isolated debt cases. Whole currency units except for exact interest fractions."""
from pathlib import Path
from datetime import date, time
from fractions import Fraction as F
import csv,json
home=Path(__file__).resolve().parent

def load():
    with (home/'records8.csv').open() as f:return list(csv.DictReader(f))

def permitted(packet,cut='10:58',scope=('Marsh','IFRS','L','G')):
    if len(scope)!=4 or not all(scope):raise ValueError('incomplete scope')
    t=time.fromisoformat(cut)
    rows=[r for r in packet if tuple(r[k] for k in ['owner','basis','portfolio','lot'])==scope
          and time.fromisoformat(r['known'])<=t
          and date.fromisoformat(r['effective'])<=date(2026,11,17)
          and (r['status'],r['authority'])==('approved','controller')]
    if len(rows)!=1:return None
    return rows[0]['version'],rows[0]['measurement']

def check(*values):
    if any(type(v)!=int or v<0 for v in values):raise ValueError('nonnegative whole currency required')

def bridge(a,v,s,l,m,reserve):
    check(a,v,s,l,m)
    if max(l,m)>a or type(reserve)!=int or reserve!=v-a+l:raise ValueError('opening amounts')
    change=l-m
    interim=reserve+(s-v)+(m-l)
    flow=s-v+m-l-interim
    return dict(impairment=change,release=interim,earnings=change+interim,
                oci=flow,comprehensive=change+interim+flow,closing=reserve+flow)

def classify_sale(packet,request='M17',cut='10:58',outright=True,price=4950000):
    approved=permitted(packet,cut)
    if approved is None:return 'hold evidence'
    if request!=approved[0]:return 'hold substitution'
    if approved[1]!='FVOCI_DEBT' or outright is not True:return 'controller review'
    z=bridge(4980000,4960000,price,0,0,-20000)
    return 'within disposal limit' if z['release']>=-25000 else 'hold limit'

def parcels(cash):
    check(cash)
    return [q for q in range(11) if cash+495000*q>=4700000 and q*3000<=25000]

def schedule():
    f=F(21,20)
    b=40000/f+1040000/f**2
    rows=[]
    for payment in (40000,1040000):
        interest=b*(f-1)
        rows.append((b,interest,payment,b+interest-payment))
        b=rows[-1][-1]
    return rows

def us(pv,decided,required,prior=0):
    check(pv,prior)
    if prior>40000:raise ValueError('prior exceeds fixture decline')
    if decided is True or required is True:
        return dict(cost=960000,allowance=0,earnings=prior-40000,reserve=0)
    if decided is not False or required is not False:return None
    acl=min(40000,max(0,1000000-pv))
    return dict(cost=1000000,allowance=acl,earnings=prior-acl,reserve=acl-40000)

def export():
    rows=load()
    return dict(scope=[permitted(rows,t) for t in ['10:52','10:54','10:58']],
        proposals=[classify_sale(rows,r) for r in ('M17','M18')],
        clean=bridge(4980000,4960000,4950000,0,0,-20000),
        impairment=[bridge(4980000,4960000,4950000,6000,m,-14000) for m in (2000,6000,9000)],
        quantities=[parcels(x) for x in (200000,750000)],
        interest=[[str(q) for q in row] for row in schedule()],
        copper=[us(985000,d,r,15000) for d,r in [(False,False),(True,False),(False,None),(None,True)]])
if __name__=='__main__':print(json.dumps(export(),indent=2))
