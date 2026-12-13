"""Separate computations in integer thousands of pounds a year."""
from itertools import product

def check(label,rows,expected):
    best=max(v for v,p in rows)
    wins=[p for v,p in rows if v==best]
    assert (best,wins)==(expected[0],[expected[1]]),(label,best,wins)
    print(label,best,wins)

fixed={(c,b) for c,b in product(range(101),repeat=2) if c>=30 and c+b<=100 and 4*b<=200}
small={(c,b) for c,b in fixed if 4*b<=2*(c+b)}
assert len(fixed-small)==210
print('idle decisions disputed',len(fixed-small))
for pool,neg,limited in [(fixed,(2200,(30,50)),(3300,(40,50))),(small,(2000,(50,50)),(2800,(40,40)))]:
    check('negative',[(-10*c+50*b,(c,b)) for c,b in pool],neg)
    check('product cap',[(20*c+50*b,(c,b)) for c,b in pool if c<=40],limited)

for r,e,want in [(0,0,(1320,8)),(3,0,(1360,9)),(4,0,(1400,10)),(8,0,(1480,12)),
                 (0,4,(1376,10)),(0,5,(1370,10)),(0,6,(1404,11)),(8,6,(1444,12))]:
    offers=[]
    for n in range(21):
        left=c=40-2*n
        path=[]
        for event in (-12,r,e-10):
            left+=event
            path.append(left)
        if min(path)>=2 and 3*2*n<=72:
            offers.append((25*c+45*2*n-6*e,n))
    check('Rowan '+str((r,e)),offers,want)

for limit,late,pledged,floor,want in [
    (0,False,8,24,(3530,(28,22,0))),(6,False,8,24,(3550,(34,16,6))),
    (6,True,8,24,(3530,(28,22,0))),(3,False,8,24,(3530,(28,22,0))),
    (0,False,0,24,(3610,(36,14,0))),(0,False,8,23,(3540,(29,21,0)))]:
    offers=[]
    for p,s,t in product(range(61+limit),range(41),range(limit+1)):
        a=60-p+t
        d=40-s-t
        if min(a,60-p if late else a)-pledged<floor or d<12 or 4*(p+s)>200:continue
        net=20*(a+d)+55*p+45*s-40*int(t>0)
        offers.append((net,(p,s,t)))
    check('group '+str((limit,late,pledged,floor)),offers,want)
    if (limit,late)==(6,False):assert min(t for v,(p,s,t) in offers if v>=3540)==5

for managed,overlap,rate,want in [
    (False,True,35,(2050,(50,30))),(True,True,35,(2050,(50,30))),
    (False,True,50,(2600,(30,40))),(True,True,50,(2560,(38,36))),
    (False,False,35,(2200,(40,40)))]:
    rows=[]
    for c,b in product(range(81),repeat=2):
        if c<20 or c+b>80 or 6*b>3*(c+b if managed else 80):continue
        if (c+2*b if overlap else max(c,2*b))>110:continue
        rows.append((20*c+rate*b,(c,b)))
    check('Harbour '+str((managed,overlap,rate)),rows,want)

for units,supply,step,want in [(66,29,1,(1773,(37,29))),(66,29,3,(1719,(39,27))),
                               (72,29,3,(1764,(42,27))),(66,26,3,(1638,(42,24)))]:
    # Deposit in half millions, note supply in millions. Continuous bound checked on paper.
    rows=[(15*x+42*y,(x,y)) for x,y in product(range(24,97),range(0,supply+1,step))
          if x+2*y<=96 and x+y<=units and 10*x+8*y<=7*(x+2*y)]
    check('Fenwick half units '+str((units,supply,step)),rows,want)
