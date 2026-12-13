"""Independent paper checks for the two synthetic packets, no lab imports."""
from itertools import combinations
from decimal import Decimal as D
from datetime import datetime,timedelta
def seconds(t):
    return (datetime.strptime(t,'%H:%M:%S')-datetime(1900,1,1)).seconds
def schedules(decisions,prep,slots,delay,inclusive):
    for t in decisions:
        ready=seconds(t)+prep
        yield next(seconds(s)+delay for s in slots if seconds(s)>ready or (inclusive and ready==seconds(s)))
def available(n,units,locks):
    return [p for p in combinations(range(1,n+1),units) if all(not set(p).intersection(group) for group in locks)]
assert available(8,4,[(1,2),(2,),(3,4)])==[(5,6,7,8)]
assert seconds('11:00:00')-seconds('10:56:59')==181
assert seconds('11:00:20')-seconds('10:59:50')==30
sales=[(i,i*49250,i*750) for i in range(1,5)]
assert not any(net>=184500 and loss<=2500 for i,net,loss in sales)
assert 50000*99*94//10000==46530
assert 4*46530-1200-184500==420
assert 190000-4*46530==3880
times=list(schedules(['11:00:20','11:00:30','11:00:31'],90,['11:02:00','11:08:00'],840,True))
assert times==[seconds('11:16:00')]*2+[seconds('11:22:00')]
print('Moorfield sales',sales,'draw surplus 420, credits in seconds from midnight',times)
assert available(9,5,[(1,),(2,3),(3,4)])==[(5,6,7,8,9)]
assert seconds('14:00:00')-seconds('13:57:00')==180
assert 40000*97*92//10000==35696
assert 5*35696-980==177500
times=[next(schedules(['14:00:10'],t,['14:01:00','14:05:00'],840,False)) for t in (50,49)]
assert times==[seconds('14:19:00'),seconds('14:15:00')]
print('Ledge net 177500, credits in seconds from midnight',times)
assert seconds('10:00:00')-seconds('09:54:59')==301
assert seconds('10:00:00')-seconds('09:58:52')==68
assert int(D('97910')*D('0.9489')*4)-4*int(D('97910')*D('0.9489'))==3
assert int(391600*D('.949'))-2000-370000==-372
print('Eastmere 301/68 seconds. Kitt combined rounding difference 3 and joint shortfall 372.')
