"""Closed, synthetic 17 November trial. Whole pounds/euros except explicit pence."""
from pathlib import Path
from fractions import Fraction as F
from datetime import time
import csv,json
home=Path(__file__).resolve().parent

def read(name):
    with (home/(name+'9.csv')).open() as f:return list(csv.DictReader(f))

def positions(rows):
    lots={}
    for r in rows:
        key=(r['source'],r['account'],r['position'])
        if key in lots or not all(key) or not r['owner']:raise ValueError('position identity')
        scale={'blocks':100000,'face':1}[r['unit']]
        q,rem=divmod(int(r['quantity'])*scale,100000)
        locked=int(r['blocked'])
        if rem or not 0<=locked<=q:raise ValueError('quantity')
        lots[key]=(r['owner'],q,q-locked)
    return lots

def pooled(rate=F(85,100),timely=False,fee=0):
    value=300000*rate
    return (value-250000,(value-fee if timely else 0)-250000)

def bounds(ticks=8470,step=1000,gbp=1200,eur=0,room=300000,retain=False):
    # Quote ticks are 1/10000 GBP per euro. Positive fixed need in this fixture.
    if not all(type(x)==int and x>=0 for x in [ticks,step,gbp,eur,room]) or not step*ticks:
        raise ValueError('terms')
    want=(250000+gbp)*10000
    unit=ticks*step
    lo=(want+unit-1)//unit
    hi=(300000-eur)//step
    if retain:
        if room*10000<want:return None
    else:hi=min(hi,room*10000//unit)
    return (lo,hi) if lo<=hi else None

def price9(euros):
    if type(euros)!=int or not 0<=euros<=300000 or euros%1000:raise ValueError('ticket')
    return 847*min(200,euros//1000)+825*max(0,euros//1000-200)

def minute(s):
    t=time.fromisoformat(s)
    if len(s)!=5 or t.tzinfo or t.second:raise ValueError('clock')
    return t.hour*60+t.minute

def replay(at,known,events=None):
    # Same-minute order is explicitly A1 ... E1 for this fixture.
    a,k=minute(at),minute(known)
    if a>k:raise ValueError('future')
    curr={r['account']:r['currency'] for r in read('matrix') if r['resource']=='cash'}
    balances={'H':250000,'T':0,'S':900000}
    seen={}
    for r in (read('legs') if events is None else events):
        if minute(r['known'])>k or minute(r['effective'])>a:continue
        if minute(r['known'])<minute(r['effective']):raise ValueError('receipt before finality')
        key=r['ref']
        if key in seen and r!=seen[key]:raise ValueError('conflicting receipt')
        seen[key]=r
    done=set()
    for r in sorted(seen.values(),key=lambda x:(x['effective'],x['ref'])):
        i=r['account']
        if i not in curr or r['currency']!=curr[i]:raise ValueError('currency')
        ref=r['ref']
        for dest,src in [('C1','B2'),('C2','C1'),('D1','C2')]:
            if ref==dest and (src not in done or minute(seen[src]['known'])>minute(r['effective'])):
                raise ValueError('missing matched predecessor')
        if ref=='C2' and int(r['amount'])!=-int(seen['C1']['amount']):raise ValueError('unmatched transfer')
        balances[i]+=int(r['amount'])
        if balances[i]<(600000 if i=='S' else 0):raise ValueError('floor '+i)
        done.add(ref)
    return balances

def first_joint(calendar,n=1):
    if type(n)!=int or n<1:raise ValueError('count')
    for d,left,right in calendar:
        if left is False or right is False:continue
        if left is not True or right is not True:return 'unresolved'
        n-=1
        if n==0:return d
    return 'unresolved'

may=[(1,True,False),(2,False,False),(3,False,False),(4,False,True),(5,True,True),(6,True,True)]

def security(price=9200,haircut=800,match=574,approval=573):
    if any(type(x)!=int or x<0 for x in (price,haircut,match,approval)) or haircut>10000:raise ValueError('terms')
    value=30*price
    advance=value*(10000-haircut)//10000
    depart=next((t for t in [580,590] if t>=max(match,approval)+6),None)
    return dict(advance=advance,net=advance-2000,room=270000-value,
                credit=depart+16 if depart else None,
                feasible=bool(depart and depart+16<=600 and value<=270000 and advance>=252000))

def check_packet(rows,retain=False):
    # Independent obligations from instructions and contract. Exact closed fixture.
    rows=list(rows)
    final=replay('10:00','10:00',rows)
    actual={r['ref']:r for r in rows}
    if set(actual)!=set('A1 B1 B2 C1 C2 D1 E1'.split()):raise ValueError('incomplete or extra postings')
    loan=int(actual['C2']['amount'])
    if not (251200<=loan<=251559 and (retain or loan==251559)):raise ValueError('mandate')
    checks=[('A1','SALE','H',900000),('B1','FX','S',-297000),('B2','FX','T',297*847),
            ('C1','LOAN','T',-loan),('C2','LOAN','H',loan),('D1','FEE','H',-1200),('E1','PAY','H',-1400000)]
    for key,group,acct,amt in checks:
        r=actual[key]
        if (r['group_id'],r['account'],r['currency'],int(r['amount']))!=(group,acct,'EUR' if acct=='S' else 'GBP',amt):
            raise ValueError('instruction')
        if max(minute(r['known']),minute(r['effective']))>600:raise ValueError('late')
    return final

def moor(north,third=False,delay=0,fee=9000,arrival=629,credit_first=True):
    # Proposed plans, no conversion, proposal gap includes the protected residual.
    if min(delay,fee)<0 or arrival<624:raise ValueError('terms')
    first=170000 if north else 200000
    second=0 if north else 200000
    p=480000+(0 if north else 345000)-(fee if third else 0)-first-second-int(third)*100000
    ready=arrival+delay<630 or (arrival+delay==630 and credit_first)
    n=320000+330000*int(north)+first+second+100000*int(third and ready)
    return [p,n-800000,max(0,820000-n),p>=300000 and n>=820000]

def export():
    times=['09:45','09:47','09:53','09:55','09:56','09:57','09:58','10:00']
    return dict(packet=check_packet(read('legs')),moor=[moor(True),moor(False),moor(False,True),moor(False,True,2)],positions=list(positions(read('positions')).values()),
                pooled=[list(map(int,pooled(timely=t,fee=f))) for t,f in [(False,0),(True,6000),(True,5000)]],
                history={t:replay(t,t) for t in times},corrected=replay('09:53','09:55'),
                orders=[bounds(),bounds(gbp=0,eur=1400),bounds(step=5000,gbp=0,eur=1400)],
                calendars=[first_joint(may,n) for n in [1,2,3]],
                support=[security(),security(match=575),security(9000,600)])
if __name__=='__main__':print(json.dumps(export(),indent=2))
