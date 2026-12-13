"""A10: replay one frozen, synthetic account register in blocks at 11:10."""
import json
REGISTER={('North','N441'):'own',('South','S882'):'client'}
DETAIL={'Alder':3,'Rose':4,'Ash':3}
STATEMENTS=[('North','N441','A9',3),('South','S882','A9',7)]
def reconcile(rows,detail):
    if set(detail)!=set(DETAIL) or any(type(v)!=int or v<0 for v in detail.values()):
        raise ValueError('incomplete subledger')
    balances={};unknown=0;total=0
    for provider,ref,alias,q in rows:
        if type(q)!=int or q<0: raise ValueError('invalid balance')
        total+=q
        category=REGISTER.get((provider,ref))
        if category is None: unknown+=q
        elif category in balances: raise ValueError('duplicate statement')
        else: balances[category]=q
    totals={'own':detail['Alder'],'client':detail['Ash']+detail['Rose']}
    deltas={k:totals[k]-balances[k] if k in balances else None for k in totals}
    blocked=unknown>0 or any(v!=0 for v in deltas.values()) or detail['Alder']<1
    free=None if blocked else detail['Alder']-1
    return dict(external=total,combined_delta=sum(totals.values())-total,unresolved=unknown,
        by_account=deltas,verified_free=free,
        decision='CHECK_MAPPING' if blocked else ('HOLD_QUANTITY' if free<4 else 'REVIEW_ONLY'))
def scenarios():
    return dict(clean=reconcile(STATEMENTS,DETAIL),
        changed=reconcile(STATEMENTS,dict(Alder=5,Rose=2,Ash=3)),
        missing=reconcile([STATEMENTS[0],('','','A9',7)],DETAIL))
if __name__=='__main__':print(json.dumps(scenarios(),indent=2))
