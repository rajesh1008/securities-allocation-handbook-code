import unittest
import liquidity7 as m
from itertools import product
from fractions import Fraction as F

class Liquidity(unittest.TestCase):
    def test_step(self):
        for price in range(9000,10501):
            for h in [0,400,700,1000,10000]:
                unit=F(price,100)*(1-F(h,10000))
                self.assertEqual(m.draw(5000000,price,h,line=6000000)>=4500000,unit>=90)
        self.assertEqual([m.draw(5000000,p,700) for p in (9677,9678)],[4499805,4500270])
        self.assertEqual(m.draw(5000000,9600,700),4464000)
    def test_blocks(self):
        for tick in range(9600,9801):
            amt=m.draw(5000000,tick,700,4525000,25000)
            self.assertEqual(amt,max(k*25000 for k in range(182) if k*25000<=465*tick))
        self.assertEqual(m.draw(5000000,9900,700,4524999,25000),4500000)
        self.assertEqual(m.draw(5000000,9710,700,4524999,5000),4515000)
        self.assertEqual(m.draw(5000000,9709,700,4524999,5000),4510000)
    def test_reverse(self):
        for parallel,strict in product((False,True),repeat=2):
            for s in range(500,561):
                t=m.credit(s,parallel,strict)
                for deadline in [548,549,553,554,558,559]:
                    valid=[v for v in (545,550,555) if v<=deadline-4]
                    ok=bool(valid) and s<=max(valid)-(11 if parallel else 15)-int(strict)
                    self.assertEqual(t is not None and t<=deadline,ok)
    def test_bad_terms(self):
        for args in [(0,9900,400),(1,0,400),(1,99,10001),(1,99,-1),(1,99,0,-1),(1,99,0,1,0)]:
            with self.assertRaises(ValueError):m.draw(*args)
        with self.assertRaises(ValueError):m.credit(-1)
    def test_inventory(self):
        r=m.load()
        self.assertEqual([v['timely_pounds'] for v in m.screen(r).values()],[4752000,0,0,0,0])
        for change in [dict(free='no'),dict(eligible='unknown'),dict(start='540'),dict(custody=''),dict(terms='F8'),dict(destination='Q'),dict(owner='Estuary')]:
            self.assertEqual(m.capacity([dict(r[0],**change)]+r[1:]),0)
        self.assertEqual(m.capacity([r[0],dict(r[1],free='yes')]),4944000)
        with self.assertRaises(ValueError):m.screen(r+r)
    def test_paths(self):
        for s,l in product((False,True),repeat=2):
            rec=m.plan(s,l)
            # Rebuild from obligation cut-offs, using cumulative due totals.
            low=max(0,4700000-200000-(0 if s else 4752000),
                    5080000-200000-(0 if s else 4752000),
                    9832600-5452000-(0 if l else 4350000))
            self.assertEqual(rec['required'],low)
            self.assertEqual(min(v+low for t,d,v in rec['path']),0)
            self.assertEqual(rec['after_standby'],69200)
            self.assertEqual(rec['viable_at_4600000'],not s)
        self.assertEqual(m.plan(transfer=30000)['after_standby'],-800)
        self.assertFalse(m.plan(transfer=30000)['viable_at_4600000'])
    def test_information(self):
        for t in range(540,581):
            feasible=[]
            for now in [0,127999,128000,4499999,4500000,4879999,4880000]:
                if now<128000:continue
                if all(now+(4880000-now)*(t+5<minute)>=due for minute,due in [(555,4500000),(580,4880000)]):
                    feasible.append(now)
            self.assertEqual(m.opening(t),min(feasible))
    def test_joint_staff(self):
        self.assertEqual(list(m.birch()),[])
        self.assertEqual(list(m.birch(short=True)),[(4,0,14,12)])
        self.assertEqual(list(m.birch(fast=True)),[(5,0,14,13)])
        self.assertEqual(list(m.birch(1,True,True)),[(5,1,14,13)])
        for t in (0,1):
            self.assertTrue(list(m.birch(t,extra=200000)))
            self.assertFalse(list(m.birch(t,extra=199999)))
    def test_sweep(self):
        self.assertEqual(list(m.birch(short=True,sweep=True)),[])
        self.assertEqual(list(m.birch(short=True,fast=True,sweep=True)),[(5,1,14,13)])
        self.assertEqual(list(m.birch(fast=True,sweep=True)),[(5,0,14,13)])
    def test_all_orders(self):
        for t,c,f,w in product((0,1),repeat=4):
            oracle=set()
            for a,b in product(range(4,21),range(t,21)):
                staff_a=set(range(a,a+6))
                staff_b=set(range(b,b+5-c))
                if staff_a&staff_b:continue
                # Without extra cash A must meet the first deadline. Both must meet the second.
                if a<=4+f and b<=6+c and (not w or b>=c):
                    oracle.add((a,b))
            self.assertEqual(oracle,{q[:2] for q in m.birch(t,c,f,w)})
    def test_restoration(self):
        for price in range(9850,10051):
            for fee in (0,1500):
                residual=200000+4950000-4700000+4600000-price*500-fee
                self.assertEqual(residual>=80000,price<=9940-fee//500)
                self.assertEqual(residual>=99000,price<=9902-fee//500)
        self.assertEqual(4753000+80000-252000,4581000)
    def test_quay(self):
        self.assertEqual(m.draw(800000,9500,1000,700000,10000),680000)
        self.assertEqual(m.draw(500000,9800,500,1000000,10000),460000)
        def orders(ready,u,v):
            return (ready+6+u<=14 and ready+10+v<=20,
                    max(ready,4)+6+u<=14 and 4+v<=20)
        self.assertEqual(orders(3,5,7),(True,False))
        self.assertEqual(orders(4,5,7),(False,False))
        self.assertEqual(orders(4,4,7),(False,True))
