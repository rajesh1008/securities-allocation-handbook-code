import unittest
from entity9 import *
class Ownership(unittest.TestCase):
    def test_identity(self):
        r=read('positions')
        self.assertEqual(list(positions(r).values()),[('Harbour',10,10),('Sound',6,0)])
        for bad in (r+r,[dict(r[1],blocked='7')],[dict(r[1],quantity='599999')]):
            self.assertRaises(ValueError,positions,bad)
    def test_pooled(self):
        for t,f,x in [(False,0,-250000),(True,6000,-1000),(True,5000,0)]:
            self.assertEqual(pooled(timely=t,fee=f),(5000,x))
    def test_enumerate(self):
        for tick in [8470,8500,8530]:
            for step in [1000,5000]:
                for gbp,eur in [(1200,0),(0,1400)]:
                    for room in [250000,251199,251200,251558,251559,300000]:
                        for retain in [True,False]:
                            valid=[]
                            for n,e in enumerate(range(0,300001,step)):
                                pounds=F(e*tick,10000)
                                sent=min(room,pounds) if retain else pounds
                                if 900000-e-eur>=600000 and sent<=room and 1150000+sent-gbp>=1400000:
                                    valid.append(n)
                            b=bounds(tick,step,gbp,eur,room,retain)
                            self.assertEqual(valid,[] if b is None else list(range(b[0],b[1]+1)))
    def test_tier(self):
        self.assertEqual([i for i in range(301) if price9(1000*i)>=251200],[300])
        self.assertEqual(price9(300000)-251200,700)
    def test_calendar(self):
        self.assertEqual([first_joint(may,i) for i in (1,2,3)],[5,6,'unresolved'])
        self.assertEqual(first_joint([(0,None,False)]+may),5)
        self.assertEqual(first_joint([(0,None,True)]+may),'unresolved')
    def test_report(self):
        self.assertEqual(replay('09:53','09:53')['T'],0)
        self.assertEqual(replay('09:53','09:55')['T'],251559)
        for t,journey,fee,debit in [('09:55',0,0,0),('09:57',251559,0,0),('09:58',0,1200,0),('10:00',0,1200,1400000)]:
            b=replay(t,t)
            self.assertEqual(b['H']+b['T']+journey+fee+debit,1401559)
            self.assertEqual(b['S'],603000)
    def test_receipts(self):
        r=read('legs')
        self.assertEqual(check_packet((r+r)[::-1]),dict(H=359,T=0,S=603000))
        self.assertEqual(replay('10:00','10:00',r[:-1])['H'],1400359)
        for i in range(len(r)):self.assertRaises(ValueError,check_packet,r[:i]+r[i+1:])
        for bad in [r+[dict(r[4],amount='251560')],r+[dict(r[4],ref='C3')]]:
            self.assertRaises(ValueError,check_packet,bad)
    def test_errors(self):
        for i,d in [(1,dict(amount='-300001')),(1,dict(amount='-296000')),(2,dict(known='09:57')),
                    (2,dict(currency='EUR')),(4,dict(amount='251560')),(3,dict(group_id='SALE'))]:
            r=read('legs')
            r[i].update(d)
            self.assertRaises(ValueError,check_packet,r)
        r=read('legs')
        for i in (4,5):r[i].update(known='10:01',effective='10:01')
        with self.assertRaisesRegex(ValueError,'floor H'):replay('10:01','10:01',r)
    def test_retention(self):
        r=read('legs')
        r[3]['amount']='-251500'
        r[4]['amount']='251500'
        self.assertRaises(ValueError,check_packet,r)
        self.assertEqual(check_packet(r,True),dict(H=300,T=59,S=603000))
    def test_security(self):
        self.assertEqual(security(),dict(advance=253920,net=251920,room=-6000,credit=596,feasible=False))
        self.assertEqual(security(9130)['advance'],251988)
        self.assertEqual(security(9131)['advance'],252015)
        self.assertEqual(security(9000,600)['net'],251800)
        self.assertTrue(security(9000,600)['feasible'])
        for d in [dict(match=575),dict(approval=575)]:
            self.assertEqual(security(9000,600,**d)['credit'],606)
            self.assertFalse(security(9000,600,**d)['feasible'])
    def test_moor(self):
        self.assertEqual(moor(True),[310000,20000,0,True])
        self.assertEqual(moor(False),[425000,-80000,100000,False])
        self.assertEqual(moor(False,True),[316000,20000,0,True])
        self.assertEqual(moor(False,True,2)[2],100000)
        self.assertEqual(moor(False,True,2,13000,628),[312000,20000,0,True])
        self.assertFalse(moor(False,True,2,13000,628,False)[3])
