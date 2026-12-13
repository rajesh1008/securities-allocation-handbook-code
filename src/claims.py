"""R1 local reservation exercise. Minutes from midnight, one day, UTC."""
from dataclasses import dataclass,asdict,replace
import sqlite3,json,tempfile
from pathlib import Path

@dataclass(frozen=True)
class Claim:
    ref:str
    purpose:str
    start:int
    end:int
    evidence:str='R1'
    owner:str='Alder'
    account:str='A7'
    lot:str='L18'

D4=Claim('REQ-D4','D4',530,690)
F8=Claim('REQ-F8','F8',525,720)
def submit(path,claim,role='controller'):
    if role!='controller': return {'result':'DENIED'}
    if (claim.owner,claim.account,claim.lot,claim.evidence)!=('Alder','A7','L18','R1'):
        return {'result':'CHECK_SOURCE'}
    if (not claim.ref or claim.purpose not in ['D4','F8'] or
        any(type(x)!=int for x in (claim.start,claim.end)) or
        not 0<=claim.start<claim.end<=1440): return {'result':'INVALID'}
    data=json.dumps(asdict(claim),sort_keys=True)
    db=sqlite3.connect(path,timeout=5,isolation_level=None)
    try:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS attempts(ref TEXT PRIMARY KEY, payload TEXT, first INTEGER, last INTEGER, accepted INTEGER, receipt TEXT)')
        old=db.execute('SELECT payload,receipt FROM attempts WHERE ref=?',(claim.ref,)).fetchone()
        if old:
            if old[0]!=data: return {'result':'CHANGED_REQUEST'}
            return dict(json.loads(old[1]),replay=True)
        # Single canonical unit scoped above. Multiple assets need a key in this query.
        conflicts=[dict(ref=r,minutes=min(b,claim.end)-max(a,claim.start))
            for r,a,b in db.execute('SELECT ref,first,last FROM attempts WHERE accepted=1 AND first<? AND last>? ORDER BY ref',(claim.end,claim.start))]
        receipt=dict(ref=claim.ref,lot=claim.lot,result='CONFLICT' if conflicts else 'RESERVED',
                     conflicts=conflicts,replay=False)
        db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?)',(claim.ref,data,claim.start,claim.end,int(not conflicts),json.dumps(receipt)))
        db.commit()
        return receipt
    finally:
        if db.in_transaction: db.rollback()
        db.close()

def rehearse():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'ledger.db'
        return [submit(p,c) for c in [D4,D4,F8,replace(D4,end=720),replace(F8,ref='LATER',start=690)]]
if __name__=='__main__':
    for r in rehearse(): print(json.dumps(r))
