import unittest
from score10 import *
class Mandate(unittest.TestCase):
    def test_hurdles(self):
        self.assertEqual([hurdle(),hurdle(30),hurdle(30,0,390),hurdle(fee=4500)],[40,45,F(375,4),45])
        for i in range(270):
            self.assertEqual(12000000*hurdle(i)*(270-i)/360/10000,36000)
        self.assertRaises(ValueError,hurdle,270)
    def test_replacement(self):
        for days,rate in [(90,480),(360,420)]:
            for a,b in [(100,100),(-100,-100),(0,0),(100,0),(0,100)]:
                x=12*M*(3600000+rate*days)
                y=12*M*(3600000+360*days)
                asset=F(x,3600000+(rate+a)*days)-12*M
                debt=F(y,3600000+(360+b)*days)-12*M
                self.assertEqual(pair(days,a,b),(asset,debt,asset-debt))
    def test_carry(self):
        self.assertEqual([d*400 if d<=90 else 36000 for d in (90,180,360)],[36000]*3)
        self.assertEqual([400*min(d,90)-200*d for d in (90,180,360)],[18000,0,-36000])
    def test_price(self):
        self.assertEqual(price(500),M)
        self.assertEqual(M-price(600),sum(F(10000)*F(50,53)**j for j in range(1,4)))
        self.assertLess(abs((price(499)-price(501))/200-D),F(1,1000000))
    def test_bounds(self):
        for stress in (False,True):
            for early in (False,True):
                base=[0,2,0 if early else 5,3,6,7,9]
                for r in table(severe=stress,early=early):
                    k=r['notes']
                    self.assertEqual(r['net'],((10-k)*30000+k*50000-260000)//4)
                    peaks=[max(base[1:j])+int(stress) for j in (2,4,5,6,7)]
                    self.assertEqual(r['days'],sum(p<=9-k for p in peaks))
                    self.assertEqual(r['margin_m'],9-k-peaks[1])
    def test_controls(self):
        self.assertEqual(choose(table()),[4])
        self.assertEqual(set(table()[5]['reject']),{'duration','cash','OCI'})
        for kw in [{'severe':True},{'cap':105},{'cap':100}]:self.assertEqual(choose(table(**kw)),[3])
        self.assertEqual(choose(table(cap=100,allowance=75000)),[2])
        self.assertEqual(choose(table(allowance=75000)),[2])
        self.assertEqual(choose(table()[5:]),[])
        self.assertEqual(choose([table()[3],dict(table()[3],notes=33)]),[3,33])
        for u in ['years',None,'months','']:self.assertRaises(ValueError,table,unit=u)
    def test_tradeoff(self):
        self.assertEqual([pref(p) for p in [4999,5000,5001]],[[4],[2,3,4],[2]])
    def test_lender(self):
        for bp in (400,440,500):
            r=wren(bp)
            self.assertEqual(r['london']+r['dublin'],30000)
            self.assertEqual(r['dublin'],(bp-200)*50)
        self.assertEqual(wren(439,12000)['notes'],1)
        self.assertEqual(wren(440,12000)['notes'],3)
        self.assertEqual(wren(fee=20000)['loan_m'],0)
        self.assertEqual(wren(fee=19999)['loan_m'],2)
