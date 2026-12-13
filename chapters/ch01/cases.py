"""Synthetic C002 cases. Money in pounds for allocation and integer pennies for invoices."""
from fractions import Fraction as F
from pathlib import Path
import csv,json
from claims import rehearse
from desk import mix
M=10**6
def route(sweep=0):
    if not 0<=sweep<=6*M: raise ValueError('sweep outside promised collection')
    return mix(40*M,12*M,F(3,2),5*M,[-6*M,sweep,-8*M,6*M-sweep],True)['bonds']
def last_start(durations,deadline=535):
    if not durations or min(durations)<0: raise ValueError('durations')
    return deadline-sum(durations)
def penny(x):
    return int(x+F(1,2) if x>=0 else x-F(1,2))
def bill(days=46,recipient='buyer',blocks=3,quote=9840,basis='clean',fee=7500):
    if recipient not in ('buyer','seller') or basis not in ('clean','dirty'): raise ValueError('terms')
    if any(type(x)!=int for x in (days,blocks,quote,fee)) or not (0<=days<184 and blocks>0 and quote>0 and fee>=0): raise ValueError('input')
    units=1000*blocks
    accrual=penny(300000*blocks*(F(days,184)-int(recipient=='seller')))
    total=units*quote+(accrual if basis=='clean' else 0)
    return dict(accrual=accrual,seller=total,debit=total+fee)
def events():
    with Path(__file__).with_name('b18.csv').open() as f: return list(csv.DictReader(f))
def minutes(t):
    h,m=map(int,t.split(':'))
    if not (0<=h<24 and 0<=m<60): raise ValueError('clock')
    return h*60+m
def snapshot(at,rows=None):
    # Only B18, same day. H1 stays open until noon. Rows labelled with analytical block IDs.
    now=minutes(at)
    if not 555<=now<720: raise ValueError('outside exercise')
    data={}
    for row in events() if rows is None else rows:
        if minutes(row['known'])>now or minutes(row['effective'])>now: continue
        if data.setdefault(row['ref'],row)!=row: raise ValueError('conflicting reference')
    sets={k:set() for k in ['agree','match','credit','cash','hold','eligible']}
    debit=0
    for row in sorted(data.values(),key=lambda r:r['known']):
        u=set(row['units'].split())
        k=row['kind']
        if k not in sets or u&sets[k] or not u: raise ValueError('duplicate or unknown')
        if k=='cash':
            amount=int(row['amount_pence'])
            if amount!=bill(blocks=len(u),fee=7500 if not debit else 0)['debit']: raise ValueError('debit')
            debit+=amount
        sets[k]|=u
    order=sets['agree']
    if len(order)!=3 or any(x-order for x in sets.values()): raise ValueError('order')
    done=sets['credit']&sets['cash']
    free=done-sets['hold']
    usable=free&sets['eligible']
    return dict(credited=len(sets['credit']),settled=len(done),pending=len(order-done),
                reserved=len(sets['hold']&done),free=len(free),eligible_free=sorted(usable),
                balance_pence=30000000-debit,unmatched=sorted(sets['credit']^sets['cash']))
def earliest(rows=None,process=10):
    for t in range(555,720-process):
        if len(snapshot(f'{t//60:02}:{t%60:02}',rows)['eligible_free'])>=2:
            return f'{(t+process)//60:02}:{(t+process)%60:02}'
    return None
def summary():
    rows=events()
    return dict(joint={k:mix(100,30,2,1,m,True) for k,m in
            [('both',[-8,-30,20]),('WD7',[-30,20]),('D4',[-8,20])]},
        sweeps={str(i):route(i) for i in (0,666666,666667,1000000)},claims=rehearse(),
        invoices=[bill(),bill(174),bill(175,'seller')],ledger={t:snapshot(t) for t in
        ['09:22','10:05','10:06','10:08','10:15','10:54','10:55']},
        pair_completion=earliest(rows),without_H1=earliest([r for r in rows if r['ref']!='H1']),
        fast_only=earliest(rows,2))
if __name__=='__main__': print(json.dumps(summary(),indent=2))
