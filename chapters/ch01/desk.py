"""Offline case 1. No dealing capability. All clocks UTC."""
from pathlib import Path
from fractions import Fraction as F
from itertools import combinations, product
from datetime import datetime as D
import sqlite3,csv,json,hashlib
home=Path(__file__).resolve().parent

def read(name):
    with (home/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))

def mix(budget,floor,cap,step,moves,retest):
    if step<=0 or budget<=0 or floor<0 or cap<0: raise ValueError("invalid mandate")
    levels=[budget]
    for movement in moves: levels.append(levels[-1]+movement)
    if min(levels)<=0: raise ValueError("nonpositive denominator")
    trials=[]
    for b in range(0,budget+1,step):
        cash=[v-b for v in levels]
        dur=[F(4*b,v) for v in levels]
        if min(cash)>=floor and max(dur if retest else dur[:1])<=cap:
            trials.append(dict(bonds=b,cash=cash,duration=list(map(str,dur)),
                               annual_10k=2*cash[0]+5*b))
    if not trials: return dict(status='INFEASIBLE',shortfall_m=max(0,floor-min(levels)))
    return max(trials,key=lambda t:t['annual_10k'])

def targets():
    d={}
    for m in read('mixes'):
        key=m['case_id']
        es=sorted((x for x in read('events') if x['case_id']==key),key=lambda x:x['utc'])
        if len({x['event_id'] for x in es})!=len(es) or len({x['utc'] for x in es})!=len(es):
            raise ValueError("duplicate or ambiguous event")
        d[key]=mix(int(m['budget_m']),int(m['floor_m']),F(m['cap_years']),int(m['step_m']),
                   [int(x['amount_m']) for x in es],bool(int(m['retest'])))
    return d

def blocks(a,b,fa,fb,local):
    # Count the available blocks independently of exhaustive pair generation.
    if min(fa,fb)<0 or (local and (a<fa or b<fb)) or fa+fb>a+b: raise ValueError("floors")
    slots=(a+b-fa-fb)//10
    x=min(slots,(a-(fa if local else 0))//10)
    y=min(slots-x,(b-(fb if local else 0))//10)
    return (2*(a+b)+30*x+20*y,10*x,10*y)

def pairs(a,b,fa,fb,local):
    rows=[]
    for x,y in product(range(0,a+1,10),range(0,b+1,10)):
        if a+b-x-y<fa+fb or (local and (a-x<fa or b-y<fb)): continue
        rows.append((5*x+4*y+2*(a-x+b-y),x,y))
    return max(rows)

def seed():
    db=sqlite3.connect(':memory:')
    db.row_factory=sqlite3.Row
    db.executescript((home/'schema.sql').read_text())
    for name in ('lots','terms','status'):
        for row in read(name):
            for k,v in row.items():
                if k.endswith('_at') or k=='value_date':
                    form='%Y-%m-%d' if k=='value_date' else '%Y-%m-%dT%H:%M'
                    if D.strptime(v,form).strftime(form)!=v: raise ValueError(k)
            db.execute('INSERT INTO '+name+' VALUES('+','.join('?'*len(row))+')',
                       [v or None for v in row.values()])
    return db

CUT='2026-12-14T08:30'
DUE='2026-12-15T09:00'
def freeze_inventory(db,cut=CUT,asof=None):
    return [dict(r) for r in db.execute((home/'query.sql').read_text(),dict(cut=cut,asof=asof or cut))]

def validate_inventory(rows):
    if sorted(x['lot_id'] for x in rows)!=['L17','L18','L19','L20']: raise ValueError('manifest')
    for x in rows:
        if x['free_units'] is None or x['haircut_bp'] is None: raise ValueError('missing '+x['lot_id'])
        if x['cash_currency']!='GBP': raise ValueError('currency')

def resolve_eligibility(rows,cut,due):
    out={}
    for x in rows:
        why=[]
        if x['owner_id']!='Alder': why.append('foreign owner')
        if not x['free_units']: why.append('pledge '+x['pledge_id'])
        if x['value_date']>cut[:10]: why.append('pending')
        if x['eligible_basis']!='C1': why.append('terms')
        if x['proceeds_at']>due: why.append('late')
        out[x['lot_id']]=dict(exclusions=why,capacity_gbp=0 if why else x['denomination']*(10000-x['haircut_bp']))
    return out

def optimise_lots(options,need):
    pool=[k for k,v in options.items() if v['capacity_gbp']>0]
    for size in range(1,len(pool)+1):
        for lots in combinations(pool,size):
            if sum(options[k]['capacity_gbp'] for k in lots)>=need: return list(lots)
    return []

def verify_feasibility(rows,selected,need,cut,due):
    if len(set(selected))!=len(selected): raise ValueError('double use')
    total=0
    for k in selected:
        x=next(r for r in rows if r['lot_id']==k)
        if not (x['owner_id']=='Alder' and x['cash_currency']=='GBP' and x['free_units']==1
            and x['pledge_id'] is None and x['eligible_basis']=='C1' and x['value_date']<=cut[:10]
            and D.fromisoformat(x['proceeds_at'])<=D.fromisoformat(due)): raise ValueError('blocked '+k)
        gross=10000*x['denomination']
        total+=gross-gross*F(x['haircut_bp'],10000)
    return total>=need

def stress_ladder(draw):
    return [50000000,50000000+draw,20000000+draw,40000000+draw]

def draft_allocation(db,cut=CUT,due=DUE):
    rows=freeze_inventory(db,cut)
    validate_inventory(rows)
    opts=resolve_eligibility(rows,cut,due)
    need=10000000
    selected=optimise_lots(opts,need)
    capacity=sum(x['capacity_gbp'] for x in opts.values())
    ok=verify_feasibility(rows,selected,need,cut,due)
    if ok!=(capacity>=need): raise ValueError('solver mismatch')
    trial=min(need,capacity)
    path=stress_ladder(trial)
    assert (min(path)>=30000000)==ok
    status='DRAFT_ONLY' if ok else 'HOLD'
    item=dict(cut=cut,due=due,mandate='C1',inputs=rows,options=opts,selected=selected,
        draw_if_approved_gbp=need if ok else 0,illustrative_draw_gbp=trial,
        best_effort_path_gbp=path,shortfall_gbp=max(0,need-capacity),state=status,
        authority='Treasurer review only. No commitment.',solver_status='FEASIBLE' if ok else 'INFEASIBLE')
    data=json.dumps(item,sort_keys=True)
    cid=hashlib.sha256(data.encode()).hexdigest()
    db.execute('INSERT OR IGNORE INTO decision VALUES(?,?,?,?,?)',(cid,'C1',item['solver_status'],cut,data))
    return dict(candidate_id=cid,**item)

def run():
    db=seed()
    old=draft_allocation(db,'2026-12-14T08:25')
    current=draft_allocation(db)
    db.execute("INSERT INTO status VALUES('L17',1,NULL,'2026-12-14T08:35','2026-12-14T08:36')")
    revised=draft_allocation(db,'2026-12-14T08:40')
    return dict(targets=targets(),prior=old,cutoff=current,conditional_release=revised,
        groups=[[blocks(*case,l) for l in (False,True)] for case in [(60,40,25,20),(50,50,15,25)]])
if __name__=='__main__': print(json.dumps(run(),indent=2))
