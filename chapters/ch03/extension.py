"""Write a synthetic draft ledger and price curve for teaching."""
import csv
from pathlib import Path
from lot import allocation
from yields import price
base=Path(__file__).resolve().parent.parent/'evidence'
def export():
    with (base/'w3-ledger.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['decision_utc','unit','state','evidence_complete','proposed','booked_by_this_draft'])
        for t in ('09:00','09:26','09:34','09:45'):
            r=allocation(t)
            for u in 'O1 O2 O3 O4 N1 N2 N3 N4 D1 D2'.split():
                state=('DRAFT_PURCHASE' if u[0]=='D' else 'PENDING' if u not in r['settled'] else 'RESERVED' if u=='O1' else 'UNRESERVED')
                w.writerow([t,u,state,u in r['eligible'],u in r['chosen'],False])
    with (base/'curve.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['annual_percent','price_per_100'])
        for i in range(121):w.writerow([i/10,price(i/1000)])
if __name__=='__main__':export()
