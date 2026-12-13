"""B18R. A frozen opening plus append-only receipts. No external effects."""
from cases import snapshot,minutes
from pathlib import Path
from dataclasses import dataclass,replace
import csv,json

@dataclass(frozen=True)
class Receipt:
    receipt:str
    event:str
    kind:str
    known:str
    effective:str
    account:str
    parent:str
    unit:str
    amount_pence:int
    def economic(self):
        return (self.kind,self.effective,self.account,self.parent,self.unit,self.amount_pence)

def packet():
    with Path(__file__).with_name('returns.csv').open() as f:
        return tuple(Receipt(**dict(r,amount_pence=int(r['amount_pence']))) for r in csv.DictReader(f))

def view(business,through,rows=None):
    t,k=minutes(business),minutes(through)
    if not 670<=t<=k<720: raise ValueError('requires 11:10 <= business <= known < noon')
    base=snapshot('11:10')
    if base['eligible_free']!=['S1b','S2a'] or base['settled']!=3 or base['unmatched']:
        raise ValueError('opening')
    observed={};seen=set();applied={}
    for r in packet() if rows is None else rows:
        if minutes(r.known)>k: continue
        if not r.receipt or r.receipt in seen: raise ValueError('receipt key')
        seen.add(r.receipt)
        if r.account!='N441' or not r.event: raise ValueError('source binding')
        if observed.setdefault(r.event,r.economic())!=r.economic(): raise ValueError('changed content')
        if not 670<=minutes(r.effective)<=minutes(r.known): raise ValueError('effect time')
        if minutes(r.effective)>t: continue
        if r.kind not in ('warning','return','refund'): raise ValueError('unknown type')
        if r.kind in applied and applied[r.kind].event!=r.event: raise ValueError('extra event')
        if r.parent!=('P1' if r.kind=='refund' else 'S1'): raise ValueError('wrong leg')
        if r.kind!='refund' and r.amount_pence!=0: raise ValueError('unexpected cash')
        if r.kind!='warning' and r.unit not in ('S1a','S1b'): raise ValueError('wrong unit')
        applied[r.kind]=r
    debit=applied.get('return');credit=applied.get('refund')
    held={'S1a','S1b','S2a'}
    if debit:held.remove(debit.unit)
    cash=base['balance_pence']+(credit.amount_pence if credit else 0)
    expected=30000000-7500-9915000*len(held)
    free=sorted(held-{'S1a'})
    if 'S1a' not in held: status='H1_IMPAIRED'
    elif credit and not debit:status='AWAIT_SECURITY'
    elif debit and not credit:status='AWAIT_CASH'
    elif credit and credit.unit!=debit.unit:status='UNIT_MISMATCH'
    elif cash!=expected:status='CASH_BREAK'
    elif 'warning' in applied and not debit:status='DISPUTED'
    else:status='REVIEW_ONLY'
    return dict(business=business,known_through=through,confirmed_units=sorted(held),status=status,
      cash_pence=cash,residual_pence=cash-expected,unreserved=free,
      proposal_units=free if status=='REVIEW_ONLY' else [],receipts=len(seen),events=sorted(observed))

def traces():
    w,r,c=packet()
    return dict(views=[view(t,k) for t,k in [('11:10','11:10'),('11:18','11:18'),('11:18','11:26'),
            ('11:18','11:30'),('11:16','11:30'),('11:15','11:30')]],
        impaired=view('11:30','11:30',(w,replace(r,unit='S1a'),replace(c,unit='S1a'))),
        fee=view('11:30','11:30',(w,r,replace(c,amount_pence=9922500))),
        replay=view('11:30','11:30',(w,r,c,replace(r,receipt='r4',known='11:30'))))
if __name__=='__main__':print(json.dumps(traces(),indent=2))
