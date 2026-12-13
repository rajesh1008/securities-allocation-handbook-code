"""Enumerate without importing the exercise engine. Monetary cash events in GBP thousands."""
from itertools import product
def feasible(opening,lot,existing,base,cap_bp,flows,floor,dur_hundredths,cap_d,oci_each,oci_max,limit):
    valid=[]
    for i in range(limit+1):
        security=i*lot
        cash=opening-security
        fractions=base if base else 12000+security
        if (existing+security)*10000>cap_bp*fractions:continue
        if security*dur_hundredths>opening*cap_d or i*oci_each>oci_max:continue
        balances=[cash+sum(flows[:t]) for t in range(len(flows)+1)]
        if min(balances)>=floor:valid.append((i,min(balances)-floor))
    return valid
for flows,expected in [([-3000,-2000,2000],2),([-3000,-2000,2000,-3000],1)]:
    r=feasible(8000,1000,2000,0,3000,flows,1000,180,50,16000,35000,6)
    assert r[-1]==(expected,0)
    print('Stave',r)
for flows,expected,margin in [([800,-1800,-1700,900],3,300),([-1800,-1700,900,800],2,0)]:
    r=feasible(5000,500,1000,10000,3000,flows,500,240,96,9000,36000,8)
    assert r[-1]==(expected,margin)
    print('Bridge End',r)
for rate,gate,want in [(400,0,27000),(400,12000,10000),(440,12000,27000),(500,12000,27000)]:
    outcomes=[]
    for notes,loan,fast in product(range(6),range(3),[False,True]):
        if fast and not loan:continue
        if 6-notes+fast*loan<5:continue
        left=(6-notes+loan)*5000+notes*15000-loan*25*rate-30000
        right=(4-loan)*5000+loan*25*rate-20000
        assert left+right==10000*notes
        if loan and right<gate:continue
        outcomes.append((left+right-3000*fast,-loan,notes))
    assert max(outcomes)[0]==want
    print('Wren',rate,gate,max(outcomes))
