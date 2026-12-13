"""Examiner arithmetic. Keep apart from the candidate packet."""
from fractions import Fraction as F
def risk(cost,payment,start,end,cap):
    pv=lambda r: F(payment*100,100+r)
    assert pv(start)==cost
    exact=cost-pv(end)
    approximate=F(payment*100*(end-start),(100+start)**2)
    assert exact < cap < approximate
    print('Full and local losses in pounds', *(f'{float(v):.2f}' for v in (exact,approximate)))
def ledger(initial,events,times,invoice):
    return [initial+sum(v for t,v in events if t<=slot)-invoice for slot in times]
for t,expected in [(604,[-3000,7000]),(613,[-3000,-3000])]:
    assert ledger(212000,[(590,-15000),(t,10000)],[600,612],200000)==expected
for extra in [7000,7001]:
    assert ledger(212000,[(590,-15000),(604,10000),(611,-extra)],[600,612],200000)==[-3000,7000-extra]
assert ledger(101000,[(710,-4000),(723,3000)],[720,725],99000)==[-2000,1000]
assert 49000*18//10==88200 and 85000-49000*9//10==40900
assert 606+4-608==2 and max(603,605)+4-608==1
assert 723+3==726 and 724+3>726
risk(200000,210000,5,6,1900)
risk(100000,102000,2,3,975)
print('Laurel and Hollow balances, amended clocks and risk comparisons verified')
