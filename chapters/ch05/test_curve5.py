import unittest,itertools,math
from fractions import Fraction as F
import curve5 as v
class Curve(unittest.TestCase):
    def test_spot(self):
        for a,b in itertools.product(range(-100,1100,50),repeat=2):
            p=v.asset(a,b)
            self.assertAlmostEqual(p,v.asset(a,500)+v.asset(500,b)-1000000)
            x,y=F(10000,10000+a),F(10000,10000+b)
            self.assertAlmostEqual(p,float(50000*x+1050000*y*y))
    def test_bootstrap(self):
        for a,b in itertools.product(range(0,1300,100),repeat=2):
            self.assertAlmostEqual(v.asset(a,b,'par',100*b),1e6)
        self.assertAlmostEqual(v.asset(600,500,'par'),1e6)
        self.assertAlmostEqual(v.asset(500,600,'par'),981581.31177,places=4)
        self.assertGreater(v.asset(600,600,'par')-v.asset(500,600,'par'),84)
    def test_endpoints(self):
        for k in ('price','growth','rate'):
            for t,r in ((1,1.04),(2,1.06)):
                self.assertAlmostEqual(v.between(400,600,t,k),1000000/r**t)
        self.assertAlmostEqual(v.between(400,600,1.5,'growth'),1e6/(math.sqrt(1.04)*1.06))
        self.assertAlmostEqual(v.between(400,600,1.5,'rate'),v.between(500,500,1.5,'growth'))
        self.assertGreater(v.between(500,500,1.5,'price'),v.between(500,500,1.5,'rate'))
    def test_bounds(self):
        for f,args in [(v.between,(400,600,2.01,'rate')),(v.pool,(400,1.01)),(v.g,(-10000,)),(v.portfolio,(2.5,500)),(v.factors,(500,500,'unknown'))]:
            with self.assertRaises(ValueError):f(*args)
    def test_curvature(self):
        for b in [-1,0,1]:
            r=v.curve(b)
            self.assertAlmostEqual(r['bent_loss'],r['full_loss'])
        r=v.curve(300)
        self.assertTrue(r['bent_loss']<53450<r['full_loss'])
        self.assertAlmostEqual(r['full_loss'],float(1000000-50000*F(25,27)-1050000*F(25,27)**2))
    def test_call(self):
        for bp in range(-50,1051):
            p,c=v.price(bp)
            self.assertEqual(c,bp<500)
            self.assertLessEqual(p,v.price(bp,'fixed')[0])
        self.assertGreater(v.price(700,'announced')[0],v.price(700)[0])
        self.assertAlmostEqual(v.price(300,strike=101)[0]-v.price(300,fee=1)[0],1/1.03)
        self.assertFalse(v.price(400,strike=101)[1])
    def test_balance(self):
        for i in range(101):
            s=i/100
            r=v.pool(600,s)
            self.assertAlmostEqual(r['first']-60000+r['second']/1.06,1e6)
            self.assertAlmostEqual(r['value'],1e6)
            for b in (400,500,700):
                diff=v.pool(b,0)['value']-v.pool(b,s)['value']
                self.assertAlmostEqual(diff,800000*s*(600-b)/10000/(1+b/10000)**2)
    def test_group(self):
        self.assertEqual(v.group(400,450000)['first'],700000)
        self.assertEqual(v.group(500,400000)['first'],460000)
        self.assertEqual(v.group(400,200000)['first'],500000)
    def test_r5(self):
        for n in range(11):
            r=v.limit(n)
            self.assertEqual(r['r5'],n<=4)
            self.assertEqual(r['amendment'],n<=2)
            self.assertAlmostEqual(1e6-r['stress'],float((1050000-100000*n)*F(25,27)+105000*n*F(25,27)**2))
    def test_mandate(self):
        free=['A3','A4','A5','A6']
        for k in range(5):
            for x in itertools.combinations(free,k):
                a,b,c=v.mandate(list(x),[z for z in free if z not in x])
                self.assertEqual((a+b,c),(8,0))
        for args in [(['A3'],['A3']),([],['A1']),(['A3','A3'],[])]:
            with self.assertRaises(ValueError):v.mandate(*args)
