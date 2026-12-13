"""Independent bounded search from the two Alder Reach instructions. No lab imports."""
from itertools import product
def options(price,limit,keep,match):
    out=[]
    for b in range(76):
        proceeds=price*b
        if 750000-10000*b<350000:continue
        lo=max(0,500000+10000+1000-180000)
        for loan in (range(lo,min(limit,proceeds)+1) if keep else [proceeds]):
            if loan>limit or match+3>47:continue
            if 180000+loan-1000-500000<10000:continue
            out.append((b,loan,proceeds-loan))
    return out
a=options(8300,335000,False,44)
b=options(8400,331000,True,44)
assert a==[(40,332000,0)] and b==[(40,331000,5000)]
assert not options(8300,335000,False,45)
assert not options(8400,331000,False,44)
print('P23 and P24 (blocks sent, pounds lent, pounds retained)',a,b)
print('No solution with late receipt match in P23 or euro-only retention in P24.')
# Moor Mutual. Independent capacity frontier in £1,000 steps for the stated two windows.
for north,extra,late,expected in [(True,0,0,0),(False,0,0,100),(False,100,0,0),(False,100,2,100)]:
    best=500
    for first,second in product(range(201),repeat=2):
        p=480+(0 if north else 345)-(9 if extra else 0)-first-second-extra
        if p<300:continue
        n=320+(330 if north else 0)+first+second+(extra if 629+late<=630 else 0)
        best=min(best,max(0,820-n))
    assert best==expected
    print('North',north,'third capacity used',extra,'delay',late,'minimum gap GBP',best*1000)
def larch(early_fee,late):
    orders=[]
    for i,j in product(range(36),repeat=2):
        if i+j>35 or 11*i>132 or 11*j>270:continue
        first=80+11*i-180-early_fee
        end=first+(0 if late else 11*j)-260-(5-early_fee)
        if min(first,end)>=20:orders.append((i,j,first,end))
    return orders
assert larch(5,False)==[(12,23,27,20)]
assert larch(0,False)==[(11,24,21,20),(12,23,32,20)]
assert not larch(5,True)
print('Larch (blocks, blocks, first remainder, final remainder)',larch(5,False),larch(0,False),larch(5,True))
